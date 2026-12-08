import json
import sys

import requests
from zeep import Client
from zeep.transports import Transport

PROXY_WSDL = "http://localhost:8000/?wsdl"


def connect(url=PROXY_WSDL):
    transport = Transport(session=requests.Session(), timeout=120)
    return Client(url, transport=transport).service


def main(argv):
    service = connect()
    if argv and argv[0] == "get":
        payload = service.getValute(argv[1], argv[2], argv[3])
    else:
        payload = service.getValutes()
    print(json.dumps(json.loads(payload), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
