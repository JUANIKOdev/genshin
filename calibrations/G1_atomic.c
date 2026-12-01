/* G1：教科书式原子保存
 * 写 temp -> fsync(temp) -> rename -> fsync(dir)
 * 任何时刻中断，磁盘上要么是完整旧版，要么是完整新版。
 */
#include "common.h"

int main(int argc, char **argv)
{
    if (parse_args(argc, argv) != 0)
        return 2;
    if (write_temp_then(opt_target, opt_new, 1, 1) != 0)
        return 1;
    if (fsync_parent_dir(opt_target) != 0)
        return 1;
    return 0;
}
