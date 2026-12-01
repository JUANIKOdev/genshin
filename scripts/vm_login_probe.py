"""通过 QEMU 串口登录 openEuler 虚机，用于首次环境验证。

用法：
    python scripts/vm_login_probe.py --password openEuler@123
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time

QEMU = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
IMAGE = r"C:\vm\openEuler-24.03-LTS-x86_64.qcow2"


def start_vm(port: int) -> subprocess.Popen:
    cmd = [
        QEMU,
        "-m", "4096",
        "-smp", "4",
        "-cpu", "max",
        "-drive", f"file={IMAGE},if=virtio",
        "-display", "none",
        "-monitor", "none",
        "-serial", f"tcp:127.0.0.1:{port},server=on,wait=off",
    ]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def connect(port: int, timeout: float = 30.0) -> socket.socket:
    end = time.time() + timeout
    while time.time() < end:
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=2)
            sock.settimeout(0.5)
            return sock
        except OSError:
            time.sleep(0.3)
    raise RuntimeError("serial port not ready")


def drain(sock: socket.socket, seconds: float, buf: list[str]) -> str:
    end = time.time() + seconds
    while time.time() < end:
        try:
            data = sock.recv(8192)
            if not data:
                break
            buf.append(data.decode("utf-8", "ignore"))
        except socket.timeout:
            continue
    return "".join(buf)


def wait_for(sock: socket.socket, needles: list[str], timeout: float, buf: list[str]) -> str | None:
    end = time.time() + timeout
    while time.time() < end:
        chunk = drain(sock, 0.5, buf)
        for needle in needles:
            if needle in chunk:
                return needle
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5555)
    ap.add_argument("--user", default="root")
    ap.add_argument("--password", required=True)
    ap.add_argument("--boot-timeout", type=float, default=180)
    args = ap.parse_args()

    vm = start_vm(args.port)
    buf: list[str] = []
    try:
        sock = connect(args.port)
        hit = wait_for(sock, ["login: "], args.boot_timeout, buf)
        if not hit:
            print("NO LOGIN PROMPT")
            print("".join(buf)[-3000:])
            return 2

        sock.sendall(f"{args.user}\n".encode())
        if not wait_for(sock, ["Password: "], 30, buf):
            print("NO PASSWORD PROMPT")
            print("".join(buf)[-2000:])
            return 3

        sock.sendall(f"{args.password}\n".encode())
        time.sleep(4)
        text = drain(sock, 3, buf)

        tail = "".join(buf)[-4000:]
        if "Login incorrect" in tail or "incorrect" in tail.lower():
            print("LOGIN FAILED")
            print(tail[-1500:])
            return 4

        if not ("#" in text or "]$" in text or "~]" in text):
            print("LOGIN UNCONFIRMED")
            print(tail[-2000:])
            return 5

        print("LOGIN OK")
        sock.sendall(b"id; cat /etc/os-release | head -3; uname -r; echo DONE_MARK\n")
        wait_for(sock, ["DONE_MARK"], 30, buf)
        print("".join(buf)[-2500:])

        sock.sendall(b"poweroff -f\n")
        time.sleep(5)
        return 0
    finally:
        try:
            vm.kill()
        except Exception:
            pass
        vm.wait(timeout=10)


if __name__ == "__main__":
    raise SystemExit(main())
