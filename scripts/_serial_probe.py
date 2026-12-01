"""临时诊断：wait=on 启动 QEMU，观察串口输出与 QEMU stderr。"""
import socket
import subprocess
import sys
import time

QEMU = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
IMG = r"C:\vm\openEuler-24.03-LTS-x86_64.qcow2"
ERR = r"C:\vm\qemu-err.log"
PORT = 5562

cmd = [
    QEMU, "-m", "4096", "-smp", "4", "-cpu", "max",
    "-drive", f"file={IMG},if=virtio",
    "-display", "none", "-monitor", "none",
    "-serial", f"tcp:127.0.0.1:{PORT},server=on,wait=on",
]
with open(ERR, "w", encoding="utf-8") as errf:
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=errf)

time.sleep(1.5)
sock = None
for _ in range(40):
    try:
        sock = socket.create_connection(("127.0.0.1", PORT), timeout=2)
        print("connected")
        break
    except OSError:
        time.sleep(0.3)
else:
    print("connect failed")
    proc.kill()
    sys.exit(1)

sock.settimeout(1.0)
buf = b""
end = time.time() + 90
while time.time() < end:
    try:
        data = sock.recv(8192)
        if not data:
            print("peer closed")
            break
        buf += data
        if b"login: " in buf:
            print("reached login prompt")
            break
    except socket.timeout:
        continue
    except Exception as exc:  # noqa: BLE001
        print("recv error:", exc)
        break

print("=== serial tail ===")
print(buf[-2500:].decode("utf-8", "ignore"))
try:
    sock.close()
except Exception:
    pass
proc.kill()
proc.wait(timeout=10)

print("=== qemu stderr ===")
with open(ERR, encoding="utf-8", errors="ignore") as f:
    print(f.read()[-1500:])
