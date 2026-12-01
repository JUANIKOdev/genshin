/* 校准集公共工具：参数解析、写文件、fsync 目录。 */
#ifndef EULERSAVE_CALIB_COMMON_H
#define EULERSAVE_CALIB_COMMON_H

#include <errno.h>
#include <fcntl.h>
#include <libgen.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static const char *opt_target = NULL;
static const char *opt_new = NULL;

static int parse_args(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--target") && i + 1 < argc) {
            opt_target = argv[++i];
        } else if (!strcmp(argv[i], "--new") && i + 1 < argc) {
            opt_new = argv[++i];
        }
    }
    if (!opt_target || !opt_new) {
        fprintf(stderr, "usage: %s --target <path> --new <path>\n", argv[0]);
        return -1;
    }
    return 0;
}

static int read_all(const char *path, char **buf, size_t *len)
{
    int fd = open(path, O_RDONLY);
    if (fd < 0)
        return -1;
    off_t size = lseek(fd, 0, SEEK_END);
    if (size < 0) {
        close(fd);
        return -1;
    }
    lseek(fd, 0, SEEK_SET);
    char *data = malloc((size_t)size + 1);
    if (!data) {
        close(fd);
        return -1;
    }
    ssize_t got = read(fd, data, (size_t)size);
    close(fd);
    if (got != size) {
        free(data);
        return -1;
    }
    data[size] = '\0';
    *buf = data;
    *len = (size_t)size;
    return 0;
}

static int write_all_fd(int fd, const char *buf, size_t len)
{
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(fd, buf + off, len - off);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        off += (size_t)n;
    }
    return 0;
}

/* 返回 0 表示成功 */
static int write_temp_then(const char *target, const char *new_path, int do_fsync, int do_rename)
{
    char tmp[4096];
    snprintf(tmp, sizeof(tmp), "%s.tmp", target);

    char *data = NULL;
    size_t len = 0;
    if (read_all(new_path, &data, &len) != 0)
        return -1;

    int fd = open(tmp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) {
        free(data);
        return -1;
    }
    int rc = write_all_fd(fd, data, len);
    if (rc == 0 && do_fsync)
        rc = fsync(fd);
    close(fd);
    free(data);
    if (rc != 0)
        return -1;

    if (!do_rename)
        return 0;
    return rename(tmp, target);
}

static int fsync_parent_dir(const char *target)
{
    char path[4096];
    snprintf(path, sizeof(path), "%s", target);
    char *dir = dirname(path);
    int fd = open(dir, O_RDONLY | O_DIRECTORY);
    if (fd < 0)
        return -1;
    int rc = fsync(fd);
    close(fd);
    return rc;
}

#endif
