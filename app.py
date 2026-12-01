"""Fetch sample travel orders concurrently and prepare a partial-success ZIP."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from zipfile import ZipFile,ZIP_DEFLATED

from django.http import HttpResponse,JsonResponse
from django.urls import path
from django.views.decorators.http import require_POST

def fetch(code):
    provider=os.environ.get("VOUCHER_PROVIDER","http://127.0.0.1:18159/")
    try:
        with urlopen(provider+"?"+urlencode({"order":code}),timeout=2) as response:
            row=json.load(response)
        if not all(isinstance(row.get(key),str) and row[key] for key in ("city","train")):
            return code,None,"invalid_provider_data"
        return code,{"order":code,"city":row["city"],"train":row["train"]},None
    except HTTPError as error:
        return code,None,"not_found" if error.code==404 else "upstream_error"
    except OSError:
        return code,None,"upstream_unavailable"
    except (ValueError,AttributeError,TypeError):
        return code,None,"invalid_provider_data"

def zipped(orders):
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(fetch,orders))
    buffer=BytesIO()
    issues=[]
    with ZipFile(buffer,"w",compression=ZIP_DEFLATED) as archive:
        for code,document,error in results:
            if error:
                issues.append({"order":code,"reason":error})
            else:
                archive.writestr(f"{code}.json",json.dumps(document,ensure_ascii=False,indent=2))
        archive.writestr("issues.json",json.dumps(issues,ensure_ascii=False,indent=2))
    return buffer.getvalue()

@require_POST
def export(request):
    try:
        body=json.loads(request.body)
        orders=body["orders"]
        valid=isinstance(orders,list) and 1<=len(orders)<=12 and all(
            isinstance(code,str) and re.fullmatch(r"[A-Z0-9-]{1,20}",code) for code in orders)
    except (KeyError,ValueError,TypeError):
        valid=False
    if not valid:
        return JsonResponse({"error":"Provide 1–12 valid order IDs"},status=400)
    response=HttpResponse(zipped(list(dict.fromkeys(orders))),content_type="application/zip")
    response.headers["Content-Disposition"]='attachment; filename="vouchers.zip"'
    return response

urlpatterns=[path("vouchers/",export)]
