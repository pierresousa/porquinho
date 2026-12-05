"""Cofre das credenciais do Pluggy: AES-256-GCM com uma chave que só existe no servidor.

- A chave vem de ``OPENFINANCE_KEY`` (32 bytes em base64), configurada no Render. Ela nunca
  fica no banco nem no código: quem tiver só uma cópia do banco (ou do backup) não lê nada.
- Cada valor cifrado é amarrado à sua conexão (dados associados = id da conexão): copiar o
  texto cifrado de uma pessoa para a linha de outra não funciona.
- Formato: ``v1:<base64(nonce de 12 bytes + texto cifrado + tag)>``. O prefixo de versão
  permite trocar a chave no futuro sem perder o que já está guardado.
"""

import base64
import binascii
import json
import os
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

VERSION = "v1"


class VaultUnavailable(Exception):
    """A chave do servidor não está configurada (ou é inválida)."""


class VaultError(Exception):
    """Não foi possível abrir o valor guardado (chave trocada ou dado adulterado)."""


def _key() -> bytes:
    raw = get_settings().openfinance_key
    if not raw:
        raise VaultUnavailable("OPENFINANCE_KEY não configurada.")
    try:
        key = base64.urlsafe_b64decode(raw.strip() + "=" * (-len(raw.strip()) % 4))
    except (binascii.Error, ValueError):
        raise VaultUnavailable("OPENFINANCE_KEY inválida.") from None
    if len(key) != 32:
        raise VaultUnavailable("OPENFINANCE_KEY precisa ter 32 bytes.")
    return key


def available() -> bool:
    try:
        _key()
    except VaultUnavailable:
        return False
    return True


def _aad(connection_id: uuid.UUID) -> bytes:
    return f"pluggy:{connection_id}".encode()


def seal(connection_id: uuid.UUID, client_id: str, client_secret: str) -> str:
    nonce = os.urandom(12)
    plain = json.dumps({"id": client_id, "secret": client_secret}).encode()
    blob = nonce + AESGCM(_key()).encrypt(nonce, plain, _aad(connection_id))
    return f"{VERSION}:{base64.b64encode(blob).decode()}"


def open_(connection_id: uuid.UUID, sealed: str) -> tuple[str, str]:
    version, _, payload = sealed.partition(":")
    if version != VERSION:
        raise VaultError("Formato desconhecido.")
    try:
        blob = base64.b64decode(payload)
        plain = AESGCM(_key()).decrypt(blob[:12], blob[12:], _aad(connection_id))
        data = json.loads(plain)
        return data["id"], data["secret"]
    except (InvalidTag, binascii.Error, ValueError, KeyError):
        raise VaultError("Não foi possível abrir a credencial guardada.") from None
