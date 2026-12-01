# 用例定义

一个用例 = 一个应用的一次保存动作 + 一个故障点 + 一套预期。

格式为 TOML（Python 3.11+ 标准库 `tomllib` 直接解析，不引入依赖）。

## 字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 唯一标识，建议 `应用-故障-注入点`，如 `sqlite-kill-p6` |
| `title` | string | 一句话说明 |
| `app.name` | string | 应用名 |
| `app.version` | string | 版本，报告里必须带 |
| `app.adapter` | string | 适配器名（M2 里的驱动实现） |
| `app.trigger` | string | 如何触发保存（命令行 / 按键 / 脚本） |
| `app.commit_signal` | string | 如何判定"应用已承诺成功"（见下） |
| `target.path` | string | 被保存的文件（相对工作目录） |
| `target.initial_file` | string | 旧版 A 的内容文件（运行时拷入工作目录） |
| `target.new_file` | string | 新版 B 的内容文件 |
| `fault.type` | enum | `kill` / `errno` / `power` |
| `fault.point` | enum | `P1`–`P6`（见 docs/framework.md 第 5 节） |
| `fault.errno` | string | 仅 `errno` 类型需要，如 `ENOSPC` / `EIO` |
| `env.os` | string | 如 `openEuler 24.03 LTS` |
| `env.fs` | string | `ext4` / `xfs` |
| `env.mount_opts` | string | 如 `data=ordered,barrier=1` |
| `env.cache_mode` | string | QEMU 缓存模式，仅掉电用；平时填 `n/a` |
| `expect.pre_commit` | array | 提交前可接受的状态，`["A","B"]` |
| `expect.post_commit` | array | 提交后可接受的状态，通常 `["B"]` |
| `repeat` | int | 重复次数，默认 5，用于算可重复性 |

## commit_signal 的写法

必须是**可观测**的事件，三选一：

- `api_return`：保存函数返回成功（需要适配器插桩）
- `ui_toast`：界面出现"已保存"（截图/OCR，稳定性差，慎用）
- `fsync_return`：目标路径相关的最后一次 fsync 返回（仅适用于自研参考实现）

真实应用优先 `api_return`；拿不到就退化为 `ui_toast`，并在报告里注明证据等级。

## 命名约定

`cases/<应用>/<故障>-<注入点>.toml`，例如 `cases/sqlite/kill-p6.toml`。
