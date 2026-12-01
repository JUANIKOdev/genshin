"""用 stdio 串口（-nographic）驱动 GRUB，给 openEuler 虚机设置 root 密码。

比 TCP 串口稳：从第一行输出开始就能看到，按键不用抢时序。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import threading
import time

QEMU = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
IMAGE = r"C:\vm\openEuler-24.03-LTS-x86_64.qcow2"

CTRL_X = b"\x18"
RIGHT = b"\x1b[C"

buf = bytearray()
lock = threading.Lock()


def reader(stream) -> None:
    while True:
        chunk = stream.read(1024)
        if not chunk:
            return
        with lock:
            buf.extend(chunk)


def snapshot() -> bytes:
    with lock:
        return bytes(buf)


ANSI = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]")
ANSI_OTHER = re.compile(rb"\x1b[()][A-Za-z0-9]|\x1b[=>]")


def clean(data: bytes) -> bytes:
    data = ANSI.sub(b"", data)
    data = ANSI_OTHER.sub(b"", data)
    data = data.replace(b"\r", b"")
    return data


def wait_for(patterns: list[bytes], timeout: float) -> bytes | None:
    end = time.time() + timeout
    while time.time() < end:
        data = clean(snapshot())
        for p in patterns:
            if p in data:
                return p
        time.sleep(0.02)
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--password", required=True)
    ap.add_argument("--mem", default="4096")
    args = ap.parse_args()

    cmd = [
        QEMU, "-m", args.mem, "-smp", "4", "-machine", "pc", "-cpu", "max",
        "-drive", f"file={IMAGE},if=virtio",
        "-nographic", "-monitor", "none",
    ]
    proc = subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    threading.Thread(target=reader, args=(proc.stdout,), daemon=True).start()

    try:
        hit = wait_for([b"highlighted entry", b"GNU GRUB"], 30)
        print("grub menu:", bool(hit))
        print(clean(snapshot())[-600:].decode("utf-8", "ignore"))

        if not hit:
            return 2

        # 第一次按键只会停住倒计时，不会被当作命令；先 ESC，再按 e
        proc.stdin.write(b"\x1b")
        proc.stdin.flush()
        time.sleep(0.5)
        proc.stdin.write(b"e")
        proc.stdin.flush()
        time.sleep(1.2)

        # 等编辑器出现（能看到内核行）
        hit = wait_for([b"vmlinuz", b"linux"], 15)
        print("editor:", bool(hit))
        print(clean(snapshot())[-1200:].decode("utf-8", "ignore"))
        if not hit:
            return 3

        proc.stdin.write(RIGHT * 200)
        time.sleep(0.3)
        proc.stdin.write(b" init=/bin/sh")
        time.sleep(0.4)
        proc.stdin.write(CTRL_X)
        proc.stdin.flush()

        hit = wait_for([b"# ", b"sh-"], 120)
        print("shell:", bool(hit))
        print(clean(snapshot())[-1500:].decode("utf-8", "ignore"))
        if not hit:
            return 4

        time.sleep(0.8)
        for c in [
            b"mount -o remount,rw /\n",
            f"echo 'root:{args.password}' | chpasswd\n".encode(),
            b"sync\n",
            b"echo SET_OK\n",
        ]:
            proc.stdin.write(c)
            proc.stdin.flush()
            time.sleep(1.8)

        text = snapshot().decode("utf-8", "ignore")
        if "SET_OK" not in text:
            print("set failed")
            return 5

        print("SET_OK")
        proc.stdin.write(b"poweroff -f\n")
        proc.stdin.flush()
        time.sleep(5)
        return 0
    finally:
        try:
            proc.kill()
        except Exception:
            pass
        proc.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
