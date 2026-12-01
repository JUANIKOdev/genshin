/* B1：原地截断重写。中断后目标文件既不是 A 也不是 B。
 * 预期：kill 与掉电都失败。
 */
#include "common.h"

#include <sys/stat.h>

int main(int argc, char **argv)
{
    if (parse_args(argc, argv) != 0)
        return 2;

    char *data = NULL;
    size_t len = 0;
    if (read_all(opt_new, &data, &len) != 0)
        return 1;

    int fd = open(opt_target, O_WRONLY | O_TRUNC);
    if (fd < 0) {
        free(data);
        return 1;
    }
    int rc = write_all_fd(fd, data, len);
    close(fd);
    free(data);
    return rc == 0 ? 0 : 1;
}
