"""Redes suportadas, fontes de dados e tokens com cotação conhecida."""

import re
from dataclasses import dataclass, field

from app.core.config import get_settings

BTC_ADDRESS = re.compile(r"^(bc1[a-z0-9]{25,87}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})$")
EVM_ADDRESS = re.compile(r"^0x[a-fA-F0-9]{40}$")


@dataclass(frozen=True)
class Token:
    symbol: str  # como aparece para o usuário
    price_symbol: str  # qual cotação usar (WETH → ETH, stablecoins → USD)
    decimals: int


@dataclass(frozen=True)
class Chain:
    key: str
    name: str
    native_symbol: str
    native_decimals: int
    kind: str  # bitcoin | evm
    chain_id: int | None = None
    explorer: str = ""
    tokens: dict[str, Token] = field(default_factory=dict)  # contrato (minúsculo) → token


def _usd(symbol: str, decimals: int) -> Token:
    return Token(symbol, "USD", decimals)


CHAINS: dict[str, Chain] = {
    "bitcoin": Chain("bitcoin", "Bitcoin", "BTC", 8, "bitcoin", explorer="https://mempool.space/address/"),
    "ethereum": Chain(
        "ethereum", "Ethereum", "ETH", 18, "evm", 1, "https://etherscan.io/address/",
        {
            "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": _usd("USDC", 6),
            "0xdac17f958d2ee523a2206206994597c13d831ec7": _usd("USDT", 6),
            "0x6b175474e89094c44da98b954eedeac495271d0f": _usd("DAI", 18),
            "0x2260fac5e5542a773aa44fbcfedf7c193bc2c599": Token("WBTC", "BTC", 8),
            "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2": Token("WETH", "ETH", 18),
        },
    ),
    "arbitrum": Chain(
        "arbitrum", "Arbitrum One", "ETH", 18, "evm", 42161, "https://arbiscan.io/address/",
        {
            "0xaf88d065e77c8cc2239327c5edb3a432268e5831": _usd("USDC", 6),
            "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9": _usd("USDT", 6),
            "0x82af49447d8a07e3bd95bd0d56f35241523fbab1": Token("WETH", "ETH", 18),
        },
    ),
    "base": Chain(
        "base", "Base", "ETH", 18, "evm", 8453, "https://basescan.org/address/",
        {
            "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": _usd("USDC", 6),
            "0x4200000000000000000000000000000000000006": Token("WETH", "ETH", 18),
        },
    ),
    "polygon": Chain(
        "polygon", "Polygon", "POL", 18, "evm", 137, "https://polygonscan.com/address/",
        {
            "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359": _usd("USDC", 6),
            "0xc2132d05d31c914a87c6611c10748aeb04b58e8f": _usd("USDT", 6),
            "0x7ceb23fd6bc0add59e62ac25578270cff1b9f619": Token("WETH", "ETH", 18),
        },
    ),
    "bsc": Chain(
        "bsc", "BNB Chain", "BNB", 18, "evm", 56, "https://bscscan.com/address/",
        {
            "0x55d398326f99059ff775485246999027b3197955": _usd("USDT", 18),
            "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d": _usd("USDC", 18),
        },
    ),
}

# Cotação: símbolo → (produto Coinbase para histórico longo, id CoinGecko)
PRICE_SOURCES: dict[str, tuple[str | None, str]] = {
    "BTC": ("BTC-USD", "bitcoin"),
    "ETH": ("ETH-USD", "ethereum"),
    "POL": ("POL-USD", "polygon-ecosystem-token"),
    "BNB": (None, "binancecoin"),
}
STABLE = "USD"


def native_price_symbol(chain: Chain) -> str:
    return chain.native_symbol


@dataclass(frozen=True)
class Source:
    """Endpoint compatível com a API do Etherscan."""

    name: str
    base_url: str
    params: dict[str, str]


def evm_sources(chain: Chain) -> list[Source]:
    """Fontes na ordem em que serão tentadas. Lista vazia = rede indisponível."""
    settings = get_settings()
    routescan = Source(
        "Routescan",
        f"https://api.routescan.io/v2/network/mainnet/evm/{chain.chain_id}/etherscan/api",
        {"apikey": settings.routescan_api_key} if settings.routescan_api_key else {},
    )
    etherscan = (
        Source(
            "Etherscan",
            "https://api.etherscan.io/v2/api",
            {"chainid": str(chain.chain_id), "apikey": settings.etherscan_api_key},
        )
        if settings.etherscan_api_key
        else None
    )
    if chain.key == "base":
        return [routescan]  # Etherscan grátis não cobre Base
    if chain.key == "bsc":
        # Etherscan grátis não cobre BNB; tentamos o Routescan e, com chave paga, o Etherscan.
        return [routescan, *([etherscan] if etherscan else [])]
    return [etherscan] if etherscan else []


def chain_status(chain: Chain) -> tuple[bool, str | None]:
    if chain.kind == "bitcoin":
        return True, None
    if not evm_sources(chain):
        return False, "Configure ETHERSCAN_API_KEY no servidor para ativar esta rede."
    if chain.key == "bsc":
        return True, "Sem fonte gratuita garantida: pode falhar no plano grátis."
    return True, None


def validate_address(chain: Chain, address: str) -> str:
    address = address.strip()
    if chain.kind == "bitcoin":
        candidate = address.lower() if address.lower().startswith("bc1") else address
        if not BTC_ADDRESS.match(candidate):
            raise ValueError("Endereço Bitcoin inválido (use um endereço que começa com bc1, 1 ou 3; xpub ainda não é suportado).")
        return candidate
    if not EVM_ADDRESS.match(address):
        raise ValueError("Endereço inválido: deve começar com 0x e ter 42 caracteres.")
    return address.lower()
