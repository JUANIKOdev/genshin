"""临时诊断：抓取开机前 8 秒的串口原始输出，确认 GRUB 菜单是否出现在串口。"""
import socket
import subprocess
import time

QEMU = r"C:\Program Files\qemu\qemu-system-x86_64.exe"
IMG = r"C:\vm\openEuler-24.03-LTS-x86_64.qcow2"
PORT = 5580

cmd = [
    QEMU, "-m", "2048", "-smp", "2", "-machine", "pc", "-cpu", "max",
    "-drive", f"file={IMG},if=virtio",
    "-display", "none", "-monitor", "none",
    "-serial", f"tcp:127.0.0.1:{PORT},server=on,wait=on",
]
proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
sock = None
for _ in range(40):
    try:
        sock = socket.create_connection(("127.0.0.1", PORT), timeout=2)
        break
    except OSError:
        time.sleep(0.2)

sock.settimeout(0.3)
buf = b""
end = time.time() + 8
while time.time() < end:
    try:
        data = sock.recv(8192)
        if data:
            buf += data
    except socket.timeout:
        continue

print("bytes:", len(buf))
print("=== raw (escaped) ===")
print(repr(buf[:3000]))
print("=== printable ===")
print(buf[:3000].decode("utf-8", "ignore"))
sock.close()
proc.kill()
proc.wait(timeout=10)
