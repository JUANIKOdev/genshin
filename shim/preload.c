/*
 * EulerSave LD_PRELOAD 注入器
 *
 * 能力：
 *   - 跟踪目标文件的 fd，只在它的保存路径上动手；
 *   - 六个注入点 P1..P6（见 docs/framework.md）；
 *   - 两种动作：kill（SIGKILL）与 errno（让系统调用失败）；
 *   - 每次动作写一行 JSONL 日志，供 runner 判断"是否命中"。
 *
 * 环境变量：
 *   EULERSAVE_TARGET  目标文件绝对路径
 *   EULERSAVE_POINT   P1..P6
 *   EULERSAVE_ACTION  kill | errno
 *   EULERSAVE_ERRNO   errno 动作使用，默认 ENOSPC
 *   EULERSAVE_LOG     JSONL 日志路径
 *
 * 构建：
 *   make -C shim          # 产出 build/libpreload.so
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

#define FD_MAX 4096
#define PATH_MAX_ 4096

enum point { P_NONE = 0, P1, P2, P3, P4, P5, P6 };

static struct {
    int inited;
    char target[PATH_MAX_];
    char target_dir[PATH_MAX_];
    enum point point;
    int action_kill;
    int inject_errno;
    int log_fd;
    pthread_mutex_t lock;

    char *fd_path[FD_MAX];
    int fd_is_dir[FD_MAX];

    int write_count;
    int fsync_count;
    int renamed;
    int pending_errno;
    int fired;
} g;

/* ---------- 基础工具 ---------- */

static void g_init(void) __attribute__((constructor));

static double now_ts(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

static void json_escape(const char *src, char *dst, size_t n)
{
    size_t j = 0;
    for (size_t i = 0; src[i] && j + 2 < n; i++) {
        char c = src[i];
        if (c == '"' || c == '\\') {
            dst[j++] = '\\';
            dst[j++] = c;
        } else if (c == '\n') {
            dst[j++] = '\\';
            dst[j++] = 'n';
        } else {
            dst[j++] = c;
        }
    }
    dst[j] = '\0';
}

static void log_event(const char *syscall_name, const char *path,
                      const char *point, const char *action)
{
    if (g.log_fd < 0)
        return;
    char epath[PATH_MAX_ * 2];
    json_escape(path ? path : "", epath, sizeof(epath));
    char line[PATH_MAX_ * 3];
    int n = snprintf(line, sizeof(line),
                     "{\"ts\":%.3f,\"pid\":%d,\"syscall\":\"%s\",\"path\":\"%s\","
                     "\"point\":\"%s\",\"action\":\"%s\"}\n",
                     now_ts(), (int)getpid(), syscall_name, epath, point, action);
    if (n > 0)
        (void)write(g.log_fd, line, (size_t)n);
}

static void do_kill(const char *syscall_name, const char *path, const char *point)
{
    pthread_mutex_lock(&g.lock);
    if (!g.fired) {
        g.fired = 1;
        log_event(syscall_name, path, point, "kill");
    }
    pthread_mutex_unlock(&g.lock);
    kill(getpid(), SIGKILL);
    _exit(137);
}

static int do_errno(const char *syscall_name, const char *path, const char *point)
{
    pthread_mutex_lock(&g.lock);
    int first = !g.fired;
    if (first) {
        g.fired = 1;
        log_event(syscall_name, path, point, "errno");
    }
    int code = g.inject_errno ? g.inject_errno : ENOSPC;
    pthread_mutex_unlock(&g.lock);
    errno = code;
    return -1;
}

static const char *point_name(enum point p)
{
    switch (p) {
    case P1: return "P1";
    case P2: return "P2";
    case P3: return "P3";
    case P4: return "P4";
    case P5: return "P5";
    case P6: return "P6";
    default: return "P0";
    }
}

static int parse_point(const char *s)
{
    if (!s || s[0] != 'P') return P_NONE;
    switch (s[1]) {
    case '1': return P1;
    case '2': return P2;
    case '3': return P3;
    case '4': return P4;
    case '5': return P5;
    case '6': return P6;
    default: return P_NONE;
    }
}

static int parse_errno(const char *s)
{
    if (!s) return ENOSPC;
    if (!strcmp(s, "ENOSPC")) return ENOSPC;
    if (!strcmp(s, "EIO")) return EIO;
    if (!strcmp(s, "EDQUOT")) return EDQUOT;
    if (!strcmp(s, "EROFS")) return EROFS;
    if (!strcmp(s, "ENOMEM")) return ENOMEM;
    return ENOSPC;
}

static void resolve_path(const char *path, char *out, size_t n)
{
    if (!path) {
        out[0] = '\0';
        return;
    }
    if (path[0] == '/') {
        snprintf(out, n, "%s", path);
        return;
    }
    char cwd[PATH_MAX_];
    if (!getcwd(cwd, sizeof(cwd))) {
        out[0] = '\0';
        return;
    }
    snprintf(out, n, "%s/%s", cwd, path);
}

static void g_init(void)
{
    memset(&g, 0, sizeof(g));
    pthread_mutex_init(&g.lock, NULL);
    g.log_fd = -1;
    g.inject_errno = ENOSPC;

    const char *target = getenv("EULERSAVE_TARGET");
    if (!target)
        return;
    snprintf(g.target, sizeof(g.target), "%s", target);

    char dir[PATH_MAX_];
    snprintf(dir, sizeof(dir), "%s", target);
    char *slash = strrchr(dir, '/');
    if (slash)
        *slash = '\0';
    snprintf(g.target_dir, sizeof(g.target_dir), "%s", dir);

    g.point = parse_point(getenv("EULERSAVE_POINT"));
    const char *action = getenv("EULERSAVE_ACTION");
    g.action_kill = action && !strcmp(action, "kill");
    if (!g.action_kill)
        g.inject_errno = parse_errno(getenv("EULERSAVE_ERRNO"));

    const char *log = getenv("EULERSAVE_LOG");
    if (log)
        g.log_fd = open(log, O_WRONLY | O_CREAT | O_APPEND, 0644);

    g.inited = 1;
}

/* ---------- fd 跟踪 ---------- */

static void track_fd(int fd, const char *path)
{
    if (fd < 0 || fd >= FD_MAX)
        return;
    char resolved[PATH_MAX_];
    resolve_path(path, resolved, sizeof(resolved));
    pthread_mutex_lock(&g.lock);
    free(g.fd_path[fd]);
    g.fd_path[fd] = strdup(resolved);
    struct stat st;
    g.fd_is_dir[fd] = (fstat(fd, &st) == 0 && S_ISDIR(st.st_mode)) ? 1 : 0;
    pthread_mutex_unlock(&g.lock);
}

static void untrack_fd(int fd)
{
    if (fd < 0 || fd >= FD_MAX)
        return;
    pthread_mutex_lock(&g.lock);
    free(g.fd_path[fd]);
    g.fd_path[fd] = NULL;
    g.fd_is_dir[fd] = 0;
    pthread_mutex_unlock(&g.lock);
}

static int fd_matches_target(int fd)
{
    if (fd < 0 || fd >= FD_MAX)
        return 0;
    pthread_mutex_lock(&g.lock);
    int match = g.fd_path[fd] && !strcmp(g.fd_path[fd], g.target);
    pthread_mutex_unlock(&g.lock);
    return match;
}

static int fd_matches_dir(int fd)
{
    if (fd < 0 || fd >= FD_MAX)
        return 0;
    pthread_mutex_lock(&g.lock);
    int match = g.fd_path[fd] && !strcmp(g.fd_path[fd], g.target_dir);
    pthread_mutex_unlock(&g.lock);
    return match;
}

/* ---------- 触发点 ---------- */

static int point_is(enum point p) { return g.point == p; }

/* 到达某个注入点：kill 立即死；errno 在入口点直接失败，其余点留到下一次调用 */
static int hit_point(enum point p, const char *syscall_name, const char *path, int at_entry)
{
    if (!g.inited || !point_is(p) || g.fired)
        return 0;

    if (g.action_kill)
        do_kill(syscall_name, path, point_name(p));

    if (at_entry)
        return do_errno(syscall_name, path, point_name(p));

    pthread_mutex_lock(&g.lock);
    g.pending_errno = 1;
    log_event(syscall_name, path, point_name(p), "errno-pending");
    pthread_mutex_unlock(&g.lock);
    return 0;
}

/* 已经到过点、等待下一次调用失败 */
static int consume_pending(const char *syscall_name, const char *path)
{
    if (!g.inited || !g.pending_errno || g.fired)
        return 0;
    return do_errno(syscall_name, path, "pending");
}

/* ---------- 真实函数 ---------- */

static int (*real_open)(const char *, int, ...);
static int (*real_open64)(const char *, int, ...);
static int (*real_openat)(int, const char *, int, ...);
static ssize_t (*real_write)(int, const void *, size_t);
static ssize_t (*real_pwrite)(int, const void *, size_t, off_t);
static int (*real_fsync)(int);
static int (*real_fdatasync)(int);
static int (*real_rename)(const char *, const char *);
static int (*real_renameat)(int, const char *, int, const char *);
static int (*real_close)(int);

static void resolve_syms(void)
{
    if (real_open) return;
    real_open = dlsym(RTLD_NEXT, "open");
    real_open64 = dlsym(RTLD_NEXT, "open64");
    real_openat = dlsym(RTLD_NEXT, "openat");
    real_write = dlsym(RTLD_NEXT, "write");
    real_pwrite = dlsym(RTLD_NEXT, "pwrite");
    real_fsync = dlsym(RTLD_NEXT, "fsync");
    real_fdatasync = dlsym(RTLD_NEXT, "fdatasync");
    real_rename = dlsym(RTLD_NEXT, "rename");
    real_renameat = dlsym(RTLD_NEXT, "renameat");
    real_close = dlsym(RTLD_NEXT, "close");
}

/* ---------- 拦截 ---------- */

int open(const char *pathname, int flags, ...)
{
    resolve_syms();
    mode_t mode = 0;
    if (flags & O_CREAT) {
        va_list ap;
        va_start(ap, flags);
        mode = (mode_t)va_arg(ap, int);
        va_end(ap);
    }
    int fd = real_open(pathname, flags, mode);
    if (fd >= 0) track_fd(fd, pathname);
    return fd;
}

int open64(const char *pathname, int flags, ...)
{
    resolve_syms();
    mode_t mode = 0;
    if (flags & O_CREAT) {
        va_list ap;
        va_start(ap, flags);
        mode = (mode_t)va_arg(ap, int);
        va_end(ap);
    }
    int fd = real_open64 ? real_open64(pathname, flags, mode) : real_open(pathname, flags, mode);
    if (fd >= 0) track_fd(fd, pathname);
    return fd;
}

int openat(int dirfd, const char *pathname, int flags, ...)
{
    resolve_syms();
    mode_t mode = 0;
    if (flags & O_CREAT) {
        va_list ap;
        va_start(ap, flags);
        mode = (mode_t)va_arg(ap, int);
        va_end(ap);
    }
    int fd = real_openat(dirfd, pathname, flags, mode);
    if (fd >= 0) {
        if (pathname[0] == '/') {
            track_fd(fd, pathname);
        } else {
            char dir[PATH_MAX_];
            char link[64];
            snprintf(link, sizeof(link), "/proc/self/fd/%d", dirfd);
            ssize_t n = readlink(link, dir, sizeof(dir) - 1);
            if (n > 0) {
                dir[n] = '\0';
                char full[PATH_MAX_];
                snprintf(full, sizeof(full), "%s/%s", dir, pathname);
                track_fd(fd, full);
            }
        }
    }
    return fd;
}

ssize_t write(int fd, const void *buf, size_t count)
{
    resolve_syms();
    int target = fd_matches_target(fd);
    if (target) {
        if (consume_pending("write", g.target))
            return -1;
        if (g.write_count == 0 && hit_point(P1, "write", g.target, 1))
            return -1;
    }
    ssize_t r = real_write(fd, buf, count);
    if (target && r >= 0) {
        pthread_mutex_lock(&g.lock);
        g.write_count++;
        int first = (g.write_count == 1);
        pthread_mutex_unlock(&g.lock);
        if (first)
            (void)hit_point(P2, "write", g.target, 0);
    }
    return r;
}

ssize_t pwrite(int fd, const void *buf, size_t count, off_t offset)
{
    resolve_syms();
    int target = fd_matches_target(fd);
    if (target && consume_pending("pwrite", g.target))
        return -1;
    ssize_t r = real_pwrite(fd, buf, count, offset);
    if (target && r >= 0) {
        pthread_mutex_lock(&g.lock);
        g.write_count++;
        int first = (g.write_count == 1);
        pthread_mutex_unlock(&g.lock);
        if (first)
            (void)hit_point(P2, "pwrite", g.target, 0);
    }
    return r;
}

static int fsync_common(const char *name, int (*fn)(int), int fd)
{
    resolve_syms();
    int target = fd_matches_target(fd);
    int dir = fd_matches_dir(fd);
    if ((target || dir) && consume_pending(name, target ? g.target : g.target_dir))
        return -1;

    int r = fn(fd);
    if (r == 0 && target) {
        pthread_mutex_lock(&g.lock);
        g.fsync_count++;
        int first = (g.fsync_count == 1);
        pthread_mutex_unlock(&g.lock);
        if (first)
            (void)hit_point(P3, name, g.target, 0);
    }
    if (r == 0 && dir) {
        pthread_mutex_lock(&g.lock);
        int renamed = g.renamed;
        pthread_mutex_unlock(&g.lock);
        if (renamed)
            (void)hit_point(P6, name, g.target_dir, 0);
    }
    return r;
}

int fsync(int fd) { return fsync_common("fsync", real_fsync, fd); }
int fdatasync(int fd) { return fsync_common("fdatasync", real_fdatasync, fd); }

int rename(const char *oldpath, const char *newpath)
{
    resolve_syms();
    char resolved[PATH_MAX_];
    resolve_path(oldpath, resolved, sizeof(resolved));
    int is_target = !strcmp(resolved, g.target);

    if (is_target) {
        if (consume_pending("rename", g.target))
            return -1;
        if (hit_point(P4, "rename", g.target, 1))
            return -1;
    }

    int r = real_rename(oldpath, newpath);
    if (r == 0 && is_target) {
        pthread_mutex_lock(&g.lock);
        g.renamed = 1;
        pthread_mutex_unlock(&g.lock);
        (void)hit_point(P5, "rename", g.target, 0);
    }
    return r;
}

int renameat(int olddirfd, const char *oldpath, int newdirfd, const char *newpath)
{
    resolve_syms();
    char resolved[PATH_MAX_];
    if (oldpath[0] == '/') {
        resolve_path(oldpath, resolved, sizeof(resolved));
    } else {
        char link[64], dir[PATH_MAX_];
        snprintf(link, sizeof(link), "/proc/self/fd/%d", olddirfd);
        ssize_t n = readlink(link, dir, sizeof(dir) - 1);
        if (n > 0) {
            dir[n] = '\0';
            snprintf(resolved, sizeof(resolved), "%s/%s", dir, oldpath);
        } else {
            resolve_path(oldpath, resolved, sizeof(resolved));
        }
    }
    int is_target = !strcmp(resolved, g.target);

    if (is_target) {
        if (consume_pending("renameat", g.target))
            return -1;
        if (hit_point(P4, "renameat", g.target, 1))
            return -1;
    }

    int r = real_renameat(olddirfd, oldpath, newdirfd, newpath);
    if (r == 0 && is_target) {
        pthread_mutex_lock(&g.lock);
        g.renamed = 1;
        pthread_mutex_unlock(&g.lock);
        (void)hit_point(P5, "renameat", g.target, 0);
    }
    return r;
}

int close(int fd)
{
    resolve_syms();
    int r = real_close(fd);
    if (r == 0)
        untrack_fd(fd);
    return r;
}
