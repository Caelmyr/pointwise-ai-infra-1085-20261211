"""HTTP entry point for camera and receiver operators."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from columngate.values import Rejection, encode

from .actions import action, decode, descriptors, run
from .cabinet import FileCabinet


LIMIT = 4 * 1024 * 1024


class Service(BaseHTTPRequestHandler):
    server_version = 'ColumnGate/1'

    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def transmit(self, status, result):
        body = encode(result).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/healthz':
            self.transmit(200, {'ok': True})
        elif self.path == '/routes':
            self.transmit(200, descriptors())
        else:
            self.transmit(404, {'error': 'route missing'})

    def do_POST(self):
        try:
            endpoint = self.endpoint()
            action(endpoint)
            payload = self.body()
            observed = run(self.server.cabinet, endpoint, payload)
        except Rejection as error:
            self.transmit(error.status, {'error': str(error)})
            return
        except OSError:
            self.transmit(500, {'error': 'cabinet unavailable'})
            return
        self.transmit(200, observed)

    def endpoint(self):
        parsed = urlsplit(self.path)
        path = parsed.path.split('/')
        if len(path) != 3 or path[1] != 'api' or not path[2] or parsed.query:
            raise Rejection('route missing', 404)
        return path[2]

    def body(self):
        if self.headers.get_content_type() != 'application/json':
            raise Rejection('content type must be application/json', 415)
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) != 1:
            raise Rejection('exactly one content length is required', 411)
        try:
            count = int(self.headers['Content-Length'])
        except ValueError as error:
            raise Rejection('invalid content length', 400) from error
        if count < 0 or count > LIMIT:
            raise Rejection('body exceeds transfer limit', 413)
        try:
            payload = self.rfile.read(count)
        except TimeoutError as error:
            raise Rejection('body read timed out', 408) from error
        if len(payload) != count:
            raise Rejection('truncated request', 400)
        return decode(payload)


def serve(state_file, host, port):
    with ThreadingHTTPServer((host, port), Service) as http:
        http.cabinet = FileCabinet(state_file)
        http.serve_forever()
