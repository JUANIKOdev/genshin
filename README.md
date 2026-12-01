# EulerSave

面向 openEuler 的应用文件保存可靠性测试工具。

> 两个程序都提示"保存失败"，我们能验证，哪个保住了用户原来的文件。

**状态**：框架已确认，处于环境准备阶段，工具代码尚未开始。

## 它做什么

在保存过程的不同阶段制造三类故障（进程中断、IO 错误、掉电），恢复后逐字节核验目标文件，
按"应用是否已承诺保存成功"判定通过或失败，输出可复跑的可靠性报告。

## 目录

```
docs/            框架、环境、验收口径
  framework.md   命题、范围、判定模型、故障矩阵、校准集、指标、排期
  env.md         环境现状、目标拓扑、安装步骤、验收清单
cases/           用例定义（TOML）与字段说明
calibrations/    已知良好/已知有缺陷的参考实现规格（待实现）
scripts/         环境自检等辅助脚本
.venv/           本地开发虚拟环境（不入库）
```

## 目标平台

- 验证平台：openEuler 24.03 LTS（x86_64），ext4 为主、xfs 抽测
- 开发平台：WSL2 Linux（工具本身是 Linux 用户态程序，依赖 LD_PRELOAD）
- 掉电实验：QEMU + openEuler 镜像，`cache=unsafe`

## 快速开始

```bash
# 环境就绪后
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m unittest discover -s tests
```

Windows 侧自检：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check_env.ps1
```
