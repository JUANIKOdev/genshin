# EulerSave

面向 openEuler 的应用文件保存可靠性测试工具。

> 两个程序都提示"保存失败"，我们能验证，哪个保住了用户原来的文件。

[English](README.en.md)

**状态**：核心代码已落地（用例模型、取证、判定、runner、LD_PRELOAD 注入器、校准集）。
Python 侧 30 个测试在本机通过；C 侧（shim 与校准集）尚未编译，等 Linux 环境。

## 它做什么

在保存过程的不同阶段制造三类故障（进程中断、IO 错误、掉电），恢复后逐字节核验目标文件，
按"应用是否已承诺保存成功"判定通过或失败，输出可复跑的可靠性报告。

## 目录

```
eulersave/           Python 核心
  case.py            用例 TOML 加载与校验
  evidence.py        文件四态取证（A / B / 其它 / 不存在）
  verdict.py         提交时刻判定矩阵
  runner.py          单次实验编排：准备目录、注入、取证、判定
  report.py          汇总与 Markdown/JSON 报告
  cli.py             run / replay / report / check
  adapters/          vim、校准集
shim/                LD_PRELOAD 注入器（C）
calibrations/        G1 + B1–B4 参考实现（C）
tests/               Python 测试（30 个）
cases/               用例与 fixtures
docs/                framework.md / env.md
scripts/             环境自检、虚机辅助
```

## 快速开始

```bash
python -m pytest -q tests          # 纯 Python，本机即可
make -C shim                       # Linux：产出 build/libpreload.so
make -C calibrations               # Linux：产出 calibrations/bin/*
python -m eulersave.cli check --case cases/example/vim-kill-p5.toml
python -m eulersave.cli run --case cases/example/vim-kill-p5.toml \
       --shim build/libpreload.so --workdir .eulersave-runs
python -m eulersave.cli report --results .eulersave-runs/*/result.json --out report.md
```

`replay` 用记录下来的证据离线复算判定，供评委复核：

```bash
python -m eulersave.cli replay --case cases/example/vim-kill-p5.toml \
       --result .eulersave-runs/vim-kill-p5.00/result.json
```

## 判定规则

以"应用是否已承诺保存成功"为界：

| 故障时刻 | 已承诺 | 磁盘状态 | 判定 |
|---|---|---|---|
| 提交前 | 否 | 完整 A | 通过 |
| 提交前 | 否 | 完整 B | 通过 |
| 提交前 | 否 | 其它 / 不存在 | 失败 |
| 提交后 | 是 | 完整 B | 通过 |
| 提交后 | 是 | 完整 A | 失败（持久性违约） |

完整定义见 `docs/framework.md`。

## 目标平台

- 验证平台：openEuler 24.03 LTS（x86_64），ext4 为主、xfs 抽测
- 开发平台：WSL2 或 QEMU 虚机（工具是 Linux 用户态程序，依赖 LD_PRELOAD）
- 掉电实验：QEMU + openEuler 镜像，`cache=unsafe`
