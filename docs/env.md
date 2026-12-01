# 环境现状与安装手册

> 实测时间：2026-12-01，本机 Windows 11（26100），32 逻辑核，C 盘剩余 190.9GB。

## 1. 本机现状

| 项 | 状态 | 说明 |
|---|---|---|
| Git | ✅ 2.56.1 | `C:\Program Files\Git\cmd\git.exe` |
| Python | ⚠️ 可用但命令是占位符 | `python` / `python3` 指向应用商店存根；真正可用的是 DSH 自带解释器 3.12.14，见下方"本机专用说明" |
| venv | ✅ 已创建 | `.venv/`，用 `--without-pip` 创建（离线），pip 待联网补 |
| 标准库 | ✅ | `tomllib` / `unittest` / `hashlib` 均可用，核心逻辑可零依赖 |
| pytest | ❌ | 未安装，且当前 shell 无法联网，装不了 |
| WSL | ⚠️ 只有 `wsl.exe` | 无任何已安装发行版，`wsl --status` 提示需 `wsl --install` |
| QEMU / gcc / clang / make / docker / gh | ❌ | 全部未安装 |
| 磁盘 | ✅ 190.9GB 可用 | 够放 openEuler 镜像 + 快照 |
| 出站网络（本 shell） | ❌ | `github.com` 被解析到 `127.0.0.1`，`git ls-remote` 失败 |

> 结论：本机只能做"离线可完成"的部分；所有下载与安装需要你在**普通终端（管理员）**里执行。

### 本机专用说明

`python` / `python3` 指向应用商店占位符，直接执行没有输出。本机实际可用的解释器是：

```
C:\Users\35201\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe
```

自检脚本支持用环境变量指定：

```powershell
$env:EULERSAVE_PYTHON = "C:\Users\35201\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
powershell -ExecutionPolicy Bypass -File scripts\check_env.ps1
```

`.venv` 已用 `python -m venv --without-pip .venv` 创建（离线可完成）；等能联网后再补：

```powershell
& $env:EULERSAVE_PYTHON -m ensurepip --upgrade
```

## 2. 目标拓扑（三层）

```
Windows 主机            WSL2 Linux                QEMU 虚拟机
编辑 / Git / 看报告  →  LD_PRELOAD 开发          →  openEuler 24.03
                         kill -9 / IO 错误实验      掉电实验（cache=unsafe）
```

为什么必须有 Linux：`LD_PRELOAD`、`/proc/<pid>/fd`、`kill -9` 语义、ext4 的 fsync/rename 行为，
在 Windows 上要么不存在、要么行为不同。工具本身是 Linux 用户态程序。

## 3. 安装步骤（需管理员 + 联网）

### 3.1 先确认虚拟化

```powershell
systeminfo | findstr /i "Hyper-V 虚拟化 Virtualization"
```

出现"已启用"或"Virtualization Enabled In Firmware: Yes"才继续；否则进 BIOS 开 VT-x/SVM。

### 3.2 WSL2 + Ubuntu（开发与 kill -9 实验）

```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default-version 2
wsl -l -v
```

装完进 WSL 验证：

```bash
uname -a
sudo apt update && sudo apt install -y build-essential strace gdb python3-pip
```

> 想直接用 openEuler 的话，可在 openEuler 官网下载 WSL rootfs，用 `wsl --import openEuler <目录> <rootfs.tar>` 导入；
> 拿不到就先用 Ubuntu 开发，最终在 QEMU 的 openEuler 上做验证。

### 3.3 QEMU（掉电实验）

```powershell
winget search qemu
winget install --id SoftwareFreedomConservancy.QEMU -e
qemu-system-x86_64 -version
```

### 3.4 openEuler 镜像

到 openEuler 官网下载 24.03 LTS 的 ISO 或 qcow2，放到 `D:\vm\` 之类的大盘目录（不要放仓库里）。

### 3.5 Python 依赖

WSL 内与 Windows venv 各装一次：

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
```

### 3.6 可选工具

```powershell
winget install GitHub.cli
```

## 4. 验收清单

Windows：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check_env.ps1
```

全绿后，WSL 内再确认：

```bash
uname -a && gcc --version | head -1 && python3 -V
```

## 5. 备选路径

| 情况 | 方案 |
|---|---|
| WSL 装不上（虚拟化不可用） | 直接 QEMU 跑 openEuler，开发也在虚拟机里做 |
| QEMU 也装不上 | 只能做注入器原型；kill -9 与掉电语义无法验证，需要换一台机器 |
| 完全没有 Linux | 项目不可行，建议换题 |

## 6. 网络说明

本机当前 shell 的出站被拦（DNS 指向 127.0.0.1），因此：

- 所有 `winget` / `wsl --install` / `pip install` 都需要你在交互式终端里执行；
- GitHub 推送同理，由你在本地仓库执行 `git push`。
