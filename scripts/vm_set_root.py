"""通过 GRUB 单用户模式给 openEuler 虚机设置 root 密码。

要点：
- 串口用 wait=on，保证从第一行 BIOS 输出开始就能看到；
- GRUB 菜单只有 1 秒，轮询到 "highlighted entry" 立刻按 e；
- 光标用连续右箭头推到行尾（比 Ctrl+E 稳），追加 init=/bin/sh；
- Ctrl+X 启动，进入 sh 后 remount rw、chpasswd、sync。

用法：python scripts/vm_set_root.py --password "DevPassw0rd!"
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import time

QEMU = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
IMAGE = r"C:\vm\openEuler-24.03-LTS-x86_64.qcow2"

CTRL_X = b"\x18"
RIGHT = b"\x1b[C"


def start_vm(port: int) -> subprocess.Popen:
    cmd = [
        QEMU,
        "-m", "4096",
        "-smp", "4",
        "-cpu", "max",
        "-drive", f"file={IMAGE},if=virtio",
        "-display", "none",
        "-monitor", "none",
        "-serial", f"tcp:127.0.0.1:{port},server=on,wait=on",
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def connect(port: int, timeout: float = 30.0) -> socket.socket:
    end = time.time() + timeout
    while time.time() < end:
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=2)
            sock.settimeout(0.05)
            return sock
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("serial port not ready")


def pump(sock: socket.socket, seconds: float, buf: list[str]) -> str:
    end = time.time() + seconds
    while time.time() < end:
        try:
            data = sock.recv(8192)
            if data:
                buf.append(data.decode("utf-8", "ignore"))
        except socket.timeout:
            continue
    return "".join(buf)


def wait_for(sock: socket.socket, needles: list[str], timeout: float, buf: list[str]) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        text = pump(sock, 0.2, buf)
        if any(n in text for n in needles):
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5563)
    ap.add_argument("--password", required=True)
    args = ap.parse_args()

    vm = start_vm(args.port)
    buf: list[str] = []
    try:
        sock = connect(args.port)

        saw_menu = False
        end = time.time() + 25
        while time.time() < end:
            text = pump(sock, 0.05, buf)
            if "highlighted entry" in text or "GNU GRUB" in text:
                saw_menu = True
                sock.sendall(b"e")
                break
        print("menu detected:", saw_menu)

        time.sleep(1.5)
        text = pump(sock, 0.6, buf)
        print("--- editor screen (tail) ---")
        print(text[-1500:])

        if "vmlinuz" not in text and "linux" not in text:
            print("NOT IN EDITOR")
            return 2

        sock.sendall(RIGHT * 200)      # 光标推到行尾
        time.sleep(0.3)
        sock.sendall(b" init=/bin/sh")
        time.sleep(0.4)
        sock.sendall(CTRL_X)
        time.sleep(0.5)

        ok = wait_for(sock, ["# ", "sh-"], 120, buf)
        print("--- shell ---", "reached" if ok else "NOT reached")
        print("".join(buf)[-1500:])
        if not ok:
            return 3

        time.sleep(0.8)
        for cmd in [
            b"mount -o remount,rw /\n",
            f"echo 'root:{args.password}' | chpasswd\n".encode(),
            b"sync\n",
            b"echo SET_OK\n",
        ]:
            sock.sendall(cmd)
            time.sleep(1.8)

        text = "".join(buf)
        if "SET_OK" not in text:
            print("--- set failed ---")
            print(text[-1500:])
            return 4

        print("SET_OK")
        sock.sendall(b"poweroff -f\n")
        time.sleep(4)
        return 0
    finally:
        try:
            vm.kill()
        except Exception:
            pass
        vm.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
