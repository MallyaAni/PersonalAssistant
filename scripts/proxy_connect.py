#!/usr/bin/env python3
import os, socket, sys, threading
from urllib.parse import urlparse
host, port = sys.argv[1], int(sys.argv[2])
p = urlparse(os.environ.get("https_proxy") or os.environ["HTTPS_PROXY"])
s = socket.create_connection((p.hostname, p.port or 3128))
req = f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n"
if p.username:
    import base64
    cred = base64.b64encode(f"{p.username}:{p.password or ''}".encode()).decode()
    req += f"Proxy-Authorization: Basic {cred}\r\n"
req += "\r\n"
s.sendall(req.encode())
buf = b""
while b"\r\n\r\n" not in buf:
    chunk = s.recv(4096)
    if not chunk: sys.exit(1)
    buf += chunk
if b" 200" not in buf.split(b"\r\n")[0]:
    sys.stderr.write(buf.decode(errors="replace")); sys.exit(1)
def pump(src, dst):
    try:
        while True:
            d = src.recv(65536)
            if not d: break
            dst.sendall(d)
    except OSError: pass
    try: dst.shutdown(socket.SHUT_WR)
    except OSError: pass
t = threading.Thread(target=pump, args=(s, sys.stdout.buffer.raw if hasattr(sys.stdout.buffer,'raw') else sys.stdout.buffer), daemon=True)
# simpler: use os fd dup
import os as _os
sock_in = _os.fdopen(_os.dup(0), 'rb', buffering=0)
sock_out = _os.fdopen(_os.dup(1), 'wb', buffering=0)
def pump2(src_read, dst):
    try:
        while True:
            d = src_read(65536)
            if not d: break
            dst.sendall(d) if isinstance(dst, socket.socket) else (dst.write(d), dst.flush())
    except OSError: pass
t1 = threading.Thread(target=pump2, args=(s.recv, sock_out), daemon=True); t1.start()
pump2(sock_in.read, s)
