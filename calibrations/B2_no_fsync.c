/* B2：临时文件 + rename，但全程不 fsync。
 * 预期：kill 能通过（页缓存还在），掉电会丢数据。
 */
#include "common.h"

int main(int argc, char **argv)
{
    if (parse_args(argc, argv) != 0)
        return 2;
    return write_temp_then(opt_target, opt_new, 0, 1) == 0 ? 0 : 1;
}
