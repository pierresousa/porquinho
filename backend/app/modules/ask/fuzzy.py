"""Comparação aproximada (erros de digitação, espaços) usando só a biblioteca padrão (difflib)."""

import re
import unicodedata
from difflib import SequenceMatcher

from app.modules.ask.brands import Brand, find_brand

SIMILAR = 0.82


def raw_norm(text: str) -> str:
    """Minúsculas e sem acentos, preservando '*' e '.' (importantes em "IFD*", "99*", "apple.com")."""
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def close_brand(subject: str) -> Brand | None:
    """Marca pelo apelido exato ou parecido ("ifod" → iFood, "netflx" → Netflix)."""
    exact = find_brand(subject)
    if exact or len(subject) < 4:
        return exact
    from app.modules.ask.brands import BRANDS

    best, score = None, 0.0
    for brand in BRANDS:
        for alias in brand.aliases:
            if len(alias) < 4:
                continue
            r = similar(subject.replace(" ", ""), alias.replace(" ", ""))
            if r > score:
                best, score = brand, r
    return best if score >= SIMILAR else None


def text_matches(subject: str, description: str) -> bool:
    """O assunto aparece na descrição: inteiro, sem espaços ("i food") ou numa palavra parecida ("netflx")."""
    raw = raw_norm(description)
    words = re.sub(r"[^\w ]", " ", raw).split()
    plain = " ".join(words)
    if subject in plain or subject.replace(" ", "") in plain.replace(" ", ""):
        return True
    if " " not in subject and len(subject) >= 4:
        return any(len(w) >= 4 and similar(subject, w) >= SIMILAR for w in words)
    return False
