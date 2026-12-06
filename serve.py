import http.server, socketserver, threading, json, datetime, sys
LOG='/tmp/cimd/fetch.log'
class H(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        with open(LOG,'a') as f:
            f.write(f"{datetime.datetime.now().isoformat()} GET {self.path} UA={self.headers.get('User-Agent')} CF={self.headers.get('Cf-Connecting-Ip')} XS={self.headers.get('X-Forwarded-For')}\n")
        return super().do_GET()
    def do_POST(self):
        l=int(self.headers.get('Content-Length',0)); b=self.rfile.read(l)
        with open(LOG,'a') as f:
            f.write(f"{datetime.datetime.now().isoformat()} POST {self.path} UA={self.headers.get('User-Agent')} BODY={b[:500]}\n")
        self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(b'{"ok":true}')
    def log_message(self,*a): pass
socketserver.TCPServer.allow_reuse_address=True
with socketserver.TCPServer(('127.0.0.1',8080),H) as httpd:
    httpd.serve_forever()
