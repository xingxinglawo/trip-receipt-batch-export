from http.server import ThreadingHTTPServer
from io import BytesIO
import json
import os
from threading import Barrier,Lock,Thread
from zipfile import ZipFile
from django.test import Client
import django

from provider import Provider

class ConcurrentProvider(Provider):
    counter=0
    mutex=Lock()
    gate=Barrier(3)

    def do_GET(self):
        with self.mutex:
            ConcurrentProvider.counter+=1
        self.gate.wait(timeout=3)
        super().do_GET()

os.environ.setdefault("DJANGO_SETTINGS_MODULE","demo_settings")
django.setup()
with ThreadingHTTPServer(("127.0.0.1",0),ConcurrentProvider) as server:
    os.environ["VOUCHER_PROVIDER"]=f"http://127.0.0.1:{server.server_port}/"
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        client=Client()
        response=client.post("/vouchers/",{"orders":["T1","T1","T2","T3"]},content_type="application/json")
        assert response.status_code==200
        with ZipFile(BytesIO(response.content)) as archive:
            assert archive.namelist()==["T1.json","T2.json","issues.json"]
            assert json.loads(archive.read("T2.json"))["city"]=="成都"
            assert json.loads(archive.read("issues.json"))==[{"order":"T3","reason":"not_found"}]
        assert ConcurrentProvider.counter==3
        assert client.post("/vouchers/",{"orders":["../X"]},content_type="application/json").status_code==400
        print("PASS: concurrent HTTP batch, 2 vouchers and 1 failure detail, duplicate order fetched once")
    finally:
        server.shutdown()
        thread.join()
