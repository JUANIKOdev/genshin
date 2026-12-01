"""临时诊断：不同 machine/cpu 组合下能否稳定启动到 login。"""
import socket
import subprocess
import sys
import time

QEMU = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
IMG = r"C:\vm\openEuler-24.03-LTS-x86_64.qcow2"


def try_boot(machine: str, cpu: str, port: int, wait_s: int = 70) -> tuple[bool, str]:
    cmd = [
        QEMU, "-m", "4096", "-smp", "4",
        "-machine", machine,
        "-cpu", cpu,
        "-drive", f"file={IMG},if=virtio",
        "-display", "none", "-monitor", "none",
        "-serial", f"tcp:127.0.0.1:{port},server=on,wait=on",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sock = None
    for _ in range(40):
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=2)
            break
        except OSError:
            time.sleep(0.2)
    if sock is None:
        proc.kill()
        return False, "no serial"
    sock.settimeout(0.5)
    buf = b""
    ok = False
    end = time.time() + wait_s
    while time.time() < end:
        try:
            data = sock.recv(8192)
            if not data:
                break
            buf += data
            if b"login: " in buf:
                ok = True
                break
            if b"Kernel panic" in buf:
                break
        except socket.timeout:
            continue
    try:
        sock.close()
    except Exception:
        pass
    proc.kill()
    proc.wait(timeout=10)
    tail = buf[-600:].decode("utf-8", "ignore")
    return ok, tail


if __name__ == "__main__":
    machine = sys.argv[1] if len(sys.argv) > 1 else "q35"
    cpu = sys.argv[2] if len(sys.argv) > 2 else "max"
    port = int(sys.argv[3]) if len(sys.argv) > 3 else 5570
    ok, tail = try_boot(machine, cpu, port)
    print("machine=", machine, "cpu=", cpu, "login=", ok)
    print(tail)
