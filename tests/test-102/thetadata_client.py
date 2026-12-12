"""ThetaData authenticated access via Muse surrogate (custom.thetadata).

Route (verified design 2026-12-12, auth pending key re-entry on correct hosts):
1. Surrogate from dynamic_credentials -> POST https://nexus-api.thetadata.us/identity/terminal/auth_user
   JSON {"apiKey": <surrogate>, ...} ; Sentinel swaps surrogate for real key on
   registered host nexus-api.thetadata.us. Response token kept in memory only.
2. Data over gRPC to mdds-01.thetadata.us:443 (official thetadata python lib).
   VM egress is proxy-only, so gRPC channel goes to a local CONNECT forwarder
   with ssl_target_name_override=mdds-01.thetadata.us.
Never prints/logs key or token.
"""
import json, os, socket, ssl, sys, threading, base64, urllib.parse, urllib.request
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import dynamic_credential_entry

AUTH_URL = "https://nexus-api.thetadata.us/identity/terminal/auth_user"
MDDS_HOST = "mdds-01.thetadata.us"

def authenticate():
    surr = os.environ.get("THETADATA_API_KEY") or dynamic_credential_entry("custom.thetadata")["surrogate"]
    body = json.dumps({"apiKey": surr, "authEnv": {"envType": "PROD"},
                       "clientName": "python",
                       "clientVersion": "thetadata-python/1.0.18"}).encode()
    req = urllib.request.Request(AUTH_URL, data=body, headers={
        "Content-Type": "application/json",
        "TD-TERMINAL-KEY": "cf58ada4-4175-11f0-860f-1e2e95c79e64",
        "Authorization": f"Bearer {surr}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read())
    return d  # contains token + user subscriptions; caller must not log token

def _proxy_tunnel(host, port):
    u = urllib.parse.urlparse(os.environ["https_proxy"])
    s = socket.create_connection((u.hostname, u.port), timeout=15)
    auth = base64.b64encode(f"{u.username}:{u.password}".encode()).decode()
    s.sendall((f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n"
               f"Proxy-Authorization: Basic {auth}\r\nProxy-Connection: Keep-Alive\r\n\r\n").encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = s.recv(4096)
        if not chunk: raise ConnectionError("proxy closed during CONNECT")
        buf += chunk
    if b" 200 " not in buf.split(b"\r\n",1)[0]:
        raise ConnectionError("CONNECT failed")
    return s, buf.split(b"\r\n\r\n",1)[1]

def _relay(a, b):
    try:
        while True:
            data = a.recv(65536)
            if not data: break
            b.sendall(data)
    except OSError: pass
    finally:
        for s in (a,b):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass

def start_forwarder(local_port=25443):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", local_port)); srv.listen(16)
    def serve():
        while True:
            client, _ = srv.accept()
            def handle(c=client):
                try:
                    up, leftover = _proxy_tunnel(MDDS_HOST, 443)
                except Exception:
                    c.close(); return
                if leftover: c.sendall(leftover)
                threading.Thread(target=_relay, args=(c,up), daemon=True).start()
                _relay(up, c)
            threading.Thread(target=handle, daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()
    return local_port

def make_client(auth, local_port=25443):
    """Build official ThetaClient with pre-authenticated token + proxied gRPC."""
    import grpc
    sys.path.insert(0, os.path.expanduser("~/workspace/thetadata/venv/lib/python3.12/site-packages"))
    from thetadata import ThetaClient
    from thetadata._proto.v3grpc import endpoints_pb2_grpc
    start_forwarder(local_port)
    client = object.__new__(ThetaClient)
    client.mdds_type = "PROD"
    from thetadata._proto.v3grpc import endpoints_pb2 as _ep
    client.auth_token = type(_ep.QueryInfo().auth_token)(session_uuid=auth.get("sessionId") or "")
    user = auth.get("user", {})
    client.email = user.get("email","")
    client.api_key = None
    client.stock_subscription = user.get("stockSubscription")
    client.options_subscription = user.get("optionsSubscription")
    client.index_subscription = user.get("indicesSubscription")
    client.dataframe_type = "pandas"
    client.mdds_host, client.mdds_port = MDDS_HOST, "443"
    creds = grpc.ssl_channel_credentials()
    channel = grpc.secure_channel(f"127.0.0.1:{local_port}", creds, options=[
        ("grpc.ssl_target_name_override", MDDS_HOST),
        ("grpc.default_authority", MDDS_HOST)])
    client.stub = endpoints_pb2_grpc.BetaThetaTerminalStub(channel)
    return client

if __name__ == "__main__":
    auth = authenticate()
    u = auth.get("user", {})
    print("auth OK; subscriptions stock/options/index:",
          u.get("stockSubscription"), u.get("optionsSubscription"), u.get("indicesSubscription"))
