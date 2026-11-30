"""Como as empresas mais comuns aparecem nos extratos e faturas brasileiros.

Fontes: faturas reais (ex.: "IFD*iFoodOsascoBR", "IFD*62667039 NOME DO RESTAURANTE", "99*SAO PAULOBR",
"DL *UberRidesS", "Uber *Trip Help.U", "MERCADOLIVRE*LOJA", "AMAZON BRSAO P", "SHOPEE *LOJA",
"Google Youtubepremium") e guias de bancos e sites de finanças sobre nomes na fatura:
IFD* = iFood Delivery Brasil; MP* = Mercado Pago; PAG* = PagSeguro/PagBank; PG*TON = Ton.

Cada marca tem os jeitos como a pessoa escreve ("aliases") e os padrões que aparecem na descrição
(sobre o texto em minúsculas, sem acentos, com "*" preservado).
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Brand:
    name: str
    aliases: tuple[str, ...]
    patterns: tuple[str, ...]

    def matches(self, raw: str) -> bool:
        return any(re.search(p, raw) for p in self.patterns)


BRANDS = (
    Brand("iFood", ("ifood", "i food", "ifd", "ifoods"), (r"\bifd\s*\*", r"\bifd\b", r"i\s?food")),
    Brand("99", ("99", "99app", "99 app", "99pop", "99 pop", "99 taxi", "99taxi", "99moto", "99 moto",
                 "noventa e nove"),
          (r"(^|\s)99\s*\*", r"\b99\s?(app|pop|tecnologia|taxi|moto|corrida|ride)", r"^99\s+\w")),
    Brand("99Food", ("99food", "99 food"), (r"\b99\s?food",)),
    Brand("99Pay", ("99pay", "99 pay"), (r"\b99\s?pay",)),
    Brand("Uber", ("uber", "uber eats", "ubereats", "uber trip"), (r"uber",)),
    Brand("Rappi", ("rappi",), (r"rappi",)),
    Brand("Zé Delivery", ("ze delivery", "zedelivery"), (r"ze\s?delivery",)),
    Brand("Mercado Livre", ("mercado livre", "mercadolivre", "meli", "ml"), (r"mercado\s?livre", r"\bmeli\b")),
    Brand("Mercado Pago", ("mercado pago", "mercadopago"), (r"mercado\s?pago", r"^mp\s*\*")),
    Brand("Amazon", ("amazon", "amzn", "amazon prime"), (r"amazon", r"\bamzn")),
    Brand("Shopee", ("shopee", "shoppe", "shope"), (r"shopee",)),
    Brand("AliExpress", ("aliexpress", "ali express"), (r"aliexpress", r"alipay")),
    Brand("Shein", ("shein",), (r"shein",)),
    Brand("Temu", ("temu",), (r"\btemu\b",)),
    Brand("Magalu", ("magalu", "magazine luiza"), (r"magalu", r"magazine\s?luiza")),
    Brand("Americanas", ("americanas",), (r"americanas",)),
    Brand("Netflix", ("netflix",), (r"netflix",)),
    Brand("Spotify", ("spotify",), (r"spotify",)),
    Brand("YouTube", ("youtube", "youtube premium"), (r"youtube",)),
    Brand("Disney+", ("disney", "disney plus", "disney+"), (r"disney",)),
    Brand("Max", ("hbo", "hbo max", "max"), (r"\bhbo", r"\bmax\.com", r"\bwbd\b")),
    Brand("Prime Video", ("prime video", "primevideo"), (r"prime\s?video",)),
    Brand("Apple", ("apple", "icloud", "app store"), (r"apple\.com", r"\bapple\b", r"icloud")),
    Brand("Google", ("google", "google play"), (r"\bgoogle",)),
    Brand("PicPay", ("picpay",), (r"picpay",)),
    Brand("PagBank", ("pagbank", "pagseguro"), (r"pagseguro", r"pagbank", r"^pag\s*\*")),
    Brand("Shell", ("shell",), (r"\bshell\b",)),
    Brand("Ipiranga", ("ipiranga",), (r"ipiranga",)),
    Brand("Petrobras", ("petrobras", "posto br", "br mania"), (r"petrobras", r"br\s?mania")),
    Brand("Sem Parar", ("sem parar", "semparar"), (r"sem\s?parar",)),
    Brand("ConectCar", ("conectcar", "conect car"), (r"conectcar",)),
    Brand("Veloe", ("veloe",), (r"veloe",)),
    Brand("Drogasil/Raia", ("drogasil", "droga raia", "raia"), (r"drogasil", r"raia")),
    Brand("Pague Menos", ("pague menos",), (r"pague\s?menos",)),
)

_BY_ALIAS = {a: b for b in BRANDS for a in b.aliases}


def find_brand(subject: str) -> Brand | None:
    return _BY_ALIAS.get(subject) or _BY_ALIAS.get(subject.replace(" ", ""))
