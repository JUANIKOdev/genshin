/* B3：temp -> fsync(temp) -> rename，但目录没有 fsync。
 * 预期：kill 通过；掉电时目录项可能未持久化。
 */
#include "common.h"

int main(int argc, char **argv)
{
    if (parse_args(argc, argv) != 0)
        return 2;
    return write_temp_then(opt_target, opt_new, 1, 1) == 0 ? 0 : 1;
}
