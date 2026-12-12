"""Manual gRPC-over-HTTP/2 client for ThetaData MDDS via VM egress proxy.

grpcio cannot reach the local forwarder in this VM (TLS WRONG_VERSION, never
connects to 127.0.0.1 listener), so speak h2 directly over a CONNECT tunnel.
Auth token lives inside protobuf QueryInfo (library-built requests); never logged.
"""
import ssl, struct
from h2.connection import H2Connection
from h2.events import ResponseReceived, DataReceived, TrailersReceived, StreamEnded, WindowUpdated
import thetadata_client as tc
from thetadata._proto import endpoints_pb2

class GrpcError(Exception):
    def __init__(self, status, msg=""):
        super().__init__(f"grpc-status={status} {msg}")
        self.status = status
    def code(self):
        import grpc
        return {5: grpc.StatusCode.NOT_FOUND}.get(self.status, grpc.StatusCode.UNKNOWN)

class ManualStub:
    def __init__(self):
        self.sock = None
        self.conn = None
        self.stream_id = 1
    def _connect(self):
        raw, leftover = tc._proxy_tunnel(tc.MDDS_HOST, 443)
        ctx = ssl.create_default_context()
        ctx.set_alpn_protocols(["h2"])
        self.sock = ctx.wrap_socket(raw, server_hostname=tc.MDDS_HOST)
        if leftover:
            raise ConnectionError("unexpected leftover bytes from proxy")
        self.conn = H2Connection()
        self.conn.initiate_connection()
        self.sock.sendall(self.conn.data_to_send())
    def call(self, method, request):
        if self.sock is None:
            self._connect()
        payload = request.SerializeToString()
        frame = b"\x00" + struct.pack(">I", len(payload)) + payload
        sid = self.stream_id; self.stream_id += 2
        headers = [(":method", "POST"),
                   (":path", f"/BetaEndpoints.BetaThetaTerminal/{method}"),
                   (":scheme", "https"), (":authority", tc.MDDS_HOST),
                   ("content-type", "application/grpc"),
                   ("user-agent", "grpc-python manual"),
                   ("te", "trailers")]
        self.conn.send_headers(sid, headers)
        self.conn.send_data(sid, frame, end_stream=True)
        self.sock.sendall(self.conn.data_to_send())
        buf = b""; status = None; msg = ""; ended = False
        while not ended:
            data = self.sock.recv(65536)
            if not data:
                raise ConnectionError("socket closed mid-RPC")
            for ev in self.conn.receive_data(data):
                if isinstance(ev, DataReceived):
                    if ev.stream_id == sid: buf += ev.data
                    self.conn.acknowledge_received_data(ev.flow_controlled_length, ev.stream_id)
                elif isinstance(ev, (ResponseReceived, TrailersReceived)):
                    for k, v in ev.headers:
                        k = k.decode() if isinstance(k, bytes) else k
                        v = v.decode() if isinstance(v, bytes) else v
                        if k == "grpc-status": status = int(v)
                        if k == "grpc-message": msg = v
                elif isinstance(ev, StreamEnded):
                    if ev.stream_id == sid: ended = True
            out = self.conn.data_to_send()
            if out: self.sock.sendall(out)
        if status not in (0, None):
            raise GrpcError(status, msg)
        # parse grpc frames
        msgs = []; i = 0
        while i + 5 <= len(buf):
            ln = struct.unpack(">I", buf[i+1:i+5])[0]
            m = endpoints_pb2.ResponseData()
            m.ParseFromString(buf[i+5:i+5+ln])
            msgs.append(m); i += 5 + ln
        return msgs
    def __getattr__(self, name):
        return lambda request: self.call(name, request)

def make_manual_client():
    auth = tc.authenticate()
    client = tc.make_client(auth)
    client.stub = ManualStub()
    return client, auth
