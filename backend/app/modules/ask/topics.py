"""Assuntos mais estreitos que uma categoria, reconhecidos pela descrição do lançamento.

"Carro" não é o mesmo que "Transporte": Uber, 99, ônibus e metrô também são transporte, mas não
são gasto com o carro. Um assunto junta os jeitos como esses gastos aparecem no extrato (postos,
estacionamentos, pedágio, oficinas, IPVA…), em qualquer categoria.

Padrões sobre o texto em minúsculas e sem acentos (ver ``fuzzy.raw_norm``).
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    name: str
    aliases: tuple[str, ...]
    patterns: tuple[str, ...]
    includes: str  # o que entra, para mostrar na resposta

    def matches(self, raw: str) -> bool:
        return any(re.search(p, raw) for p in self.patterns)


FUEL = (
    r"\bposto\b", r"\bpostos\b", r"auto\s?posto", r"combust", r"gasolina", r"etanol", r"diesel", r"\bgnv\b",
    r"abastec", r"\bshell\b", r"ipiranga", r"petrobras", r"\bbr\s?mania\b", r"\bpetro\b", r"raizen",
    r"\bale\s(combust|posto)", r"\bsim\s(posto|rede)", r"\bbuffon\b",
)
PARKING = (
    r"estacion", r"estapar", r"\bparking\b", r"zona\s?azul", r"\bindigo\b", r"multipark", r"\bpare\s?bem\b",
    r"\bpark\b", r"\bvaga\b",
)
TOLL = (
    r"pedagio", r"sem\s?parar", r"conectcar", r"\bveloe\b", r"move\s?mais", r"\btaggy\b", r"\bccr\b",
    r"ecovias", r"arteris", r"autoban", r"\becorodovias\b", r"\bviaoeste\b",
)
UPKEEP = (
    r"oficina", r"mecanic", r"auto\s?center", r"autocenter", r"\bpneu", r"auto\s?pecas", r"autopecas",
    r"borrachar", r"funilaria", r"lava\s?jato", r"lava\s?rapido", r"lavagem\sautomotiva", r"troca\sde\soleo",
    r"\bpit\s?stop\b", r"\bbosch\scar\b", r"alinhamento", r"balanceamento", r"\bretifica",
)
PAPERS = (
    r"\bipva\b", r"licenciamento", r"\bdetran", r"\bdpvat\b", r"multa\s(de\s)?transito", r"\bcnh\b",
)
INSURANCE = (
    r"seguro\s?auto", r"auto\s?seguro", r"seguro\s(do\s)?(carro|veiculo|moto)", r"porto\sseguro\sauto",
    r"\byouse\sauto\b", r"azul\sseguro",
)

TOPICS = (
    Topic("Carro", ("carro", "carros", "veiculo", "veiculos", "automovel", "moto", "motos", "auto"),
          FUEL + PARKING + TOLL + UPKEEP + PAPERS + INSURANCE,
          "combustível, estacionamento, pedágio, manutenção, IPVA e seguro"),
    Topic("Combustível", ("combustivel", "gasolina", "etanol", "alcool", "diesel", "posto", "postos",
                          "abastecimento", "abastecer"), FUEL, "postos e combustível"),
    Topic("Estacionamento", ("estacionamento", "estacionamentos", "zona azul", "estacionar"), PARKING,
          "estacionamentos e zona azul"),
    Topic("Pedágio", ("pedagio", "pedagios", "sem parar", "tag"), TOLL, "pedágio e tags (Sem Parar, ConectCar, Veloe)"),
    Topic("Manutenção do carro", ("oficina", "mecanico", "manutencao do carro", "revisao do carro", "pneu", "pneus",
                                  "lava jato", "lavagem"), UPKEEP, "oficina, peças, pneus e lavagem"),
)

_BY_ALIAS = {alias: t for t in TOPICS for alias in t.aliases}


def find_topic(subject: str) -> Topic | None:
    return _BY_ALIAS.get(subject.strip())
