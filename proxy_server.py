import json
from datetime import datetime
from xml.sax.saxutils import escape

from flask import Flask, Response, request
from lxml import etree

from cbr_client import CbrClient

SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
TNS = "urn:cbr-proxy"
DATE_FORMATS = (
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%d.%m.%y",
    "%Y%m%d",
    "%m/%d/%Y",
)

WSDL = """<?xml version="1.0" encoding="utf-8"?>
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
             xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
             xmlns:xsd="http://www.w3.org/2001/XMLSchema"
             xmlns:tns="urn:cbr-proxy"
             targetNamespace="urn:cbr-proxy"
             name="CbrProxy">
  <types>
    <xsd:schema targetNamespace="urn:cbr-proxy" elementFormDefault="qualified">
      <xsd:element name="getValutes">
        <xsd:complexType>
          <xsd:sequence/>
        </xsd:complexType>
      </xsd:element>
      <xsd:element name="getValutesResponse">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="return" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>
      <xsd:element name="getValute">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="code" type="xsd:string"/>
            <xsd:element name="dateFrom" type="xsd:string"/>
            <xsd:element name="dateTo" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>
      <xsd:element name="getValuteResponse">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="return" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>
    </xsd:schema>
  </types>
  <message name="getValutesIn">
    <part name="parameters" element="tns:getValutes"/>
  </message>
  <message name="getValutesOut">
    <part name="parameters" element="tns:getValutesResponse"/>
  </message>
  <message name="getValuteIn">
    <part name="parameters" element="tns:getValute"/>
  </message>
  <message name="getValuteOut">
    <part name="parameters" element="tns:getValuteResponse"/>
  </message>
  <portType name="CbrProxyPort">
    <operation name="getValutes">
      <input message="tns:getValutesIn"/>
      <output message="tns:getValutesOut"/>
    </operation>
    <operation name="getValute">
      <input message="tns:getValuteIn"/>
      <output message="tns:getValuteOut"/>
    </operation>
  </portType>
  <binding name="CbrProxyBinding" type="tns:CbrProxyPort">
    <soap:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
    <operation name="getValutes">
      <soap:operation soapAction="getValutes"/>
      <input><soap:body use="literal"/></input>
      <output><soap:body use="literal"/></output>
    </operation>
    <operation name="getValute">
      <soap:operation soapAction="getValute"/>
      <input><soap:body use="literal"/></input>
      <output><soap:body use="literal"/></output>
    </operation>
  </binding>
  <service name="CbrProxyService">
    <port name="CbrProxyPort" binding="tns:CbrProxyBinding">
      <soap:address location="__ADDRESS__"/>
    </port>
  </service>
</definitions>
"""

app = Flask(__name__)
cbr = CbrClient()


def parse_date(value):
    value = (value or "").strip()
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        pass
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError("не удалось разобрать дату: " + value)


def op_get_valutes():
    rates = cbr.get_curs_on_date()
    codes = {v["num_code"]: v["code"] for v in cbr.enum_valutes()}
    return [
        {
            "code": codes.get(row["num_code"], row["char_code"]),
            "name": row["name"],
            "value": row["value"],
        }
        for row in rates
    ]


def op_get_valute(code, dateFrom, dateTo):
    rows = cbr.get_curs_dynamic(parse_date(dateFrom), parse_date(dateTo), code)
    return [
        {"date": datetime.fromisoformat(row["date"]).strftime("%d.%m.%Y"), "value": row["value"]}
        for row in rows
    ]


OPS = {"getValutes": op_get_valutes, "getValute": op_get_valute}


def soap_envelope(body):
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        f"<soap:Body>{body}</soap:Body>"
        "</soap:Envelope>"
    )


def soap_reply(name, payload):
    body = (
        f'<tns:{name}Response xmlns:tns="{TNS}">'
        f"<tns:return>{escape(json.dumps(payload, ensure_ascii=False))}</tns:return>"
        f"</tns:{name}Response>"
    )
    return Response(soap_envelope(body), mimetype="text/xml")


def soap_fault(reason):
    body = (
        "<soap:Fault>"
        "<faultcode>soap:Server</faultcode>"
        f"<faultstring>{escape(reason)}</faultstring>"
        "</soap:Fault>"
    )
    return Response(soap_envelope(body), status=500, mimetype="text/xml")


@app.get("/")
def wsdl():
    return Response(WSDL.replace("__ADDRESS__", request.url_root), mimetype="text/xml")


@app.post("/")
def soap():
    try:
        root = etree.fromstring(request.get_data())
        call = root.find(f"{{{SOAP_NS}}}Body")[0]
        name = etree.QName(call).localname
        handler = OPS.get(name)
        if handler is None:
            return soap_fault("неизвестная операция: " + name)
        args = {etree.QName(node).localname: (node.text or "") for node in call}
        return soap_reply(name, handler(**args))
    except Exception as error:
        return soap_fault(str(error))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)
