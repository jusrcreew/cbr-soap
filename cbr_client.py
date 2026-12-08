from datetime import datetime

import requests
from zeep import Client, Settings
from zeep.transports import Transport

CBR_WSDL = "https://www.cbr.ru/DailyInfoWebServ/DailyInfo.asmx?WSDL"


def text(node, tag):
    value = node.findtext(tag)
    return "" if value is None else " ".join(value.split())


def money(value):
    return round(float(value.replace(",", ".")), 4) if value else 0.0


class CbrClient:
    def __init__(self, wsdl=CBR_WSDL, timeout=30):
        session = requests.Session()
        transport = Transport(session=session, timeout=timeout)
        settings = Settings(strict=False, xml_huge_tree=True)
        self.service = Client(wsdl, transport=transport, settings=settings).service

    def get_curs_on_date(self, on_date=None):
        data = self.service.GetCursOnDateXML(on_date or datetime.now())
        return [
            {
                "num_code": text(item, "Vcode"),
                "char_code": text(item, "VchCode"),
                "name": text(item, "Vname"),
                "value": money(text(item, "VunitRate")),
            }
            for item in data
        ]

    def enum_valutes(self):
        data = self.service.EnumValutesXML(False)
        return [
            {
                "code": text(item, "Vcode"),
                "num_code": text(item, "VnumCode"),
                "char_code": text(item, "VcharCode"),
                "name": text(item, "Vname"),
            }
            for item in data
        ]

    def get_curs_dynamic(self, date_from, date_to, code):
        data = self.service.GetCursDynamicXML(date_from, date_to, code)
        return [
            {
                "date": text(item, "CursDate"),
                "value": money(text(item, "VunitRate")),
            }
            for item in data
        ]
