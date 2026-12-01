"""Expose sample travel orders locally for the voucher exporter."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from urllib.parse import parse_qs,urlsplit

class Provider(BaseHTTPRequestHandler):
    ORDERS={"T1":{"city":"重庆","train":"G-demo-1"},"T2":{"city":"成都","train":"G-demo-2"}}

    def do_GET(self):
        key=parse_qs(urlsplit(self.path).query).get("order",[""])[0]
        row=self.ORDERS.get(key)
        body=json.dumps(row or {}).encode("utf-8")
        self.send_response(200 if row else 404)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__=="__main__":
    with ThreadingHTTPServer(("127.0.0.1",18159),Provider) as server:
        server.serve_forever()
