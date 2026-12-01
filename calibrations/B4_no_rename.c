/* B4：写完 temp 并 fsync，直接返回成功，却忘记 rename。
 * 预期：提交后仍是旧版，判"持久性违约"。
 */
#include "common.h"

int main(int argc, char **argv)
{
    if (parse_args(argc, argv) != 0)
        return 2;
    return write_temp_then(opt_target, opt_new, 1, 0) == 0 ? 0 : 1;
}
