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
    source: str = "etherscan"  # etherscan (plano grátis cobre) | routescan (grátis, sem chave)
    native_price: str | None = None  # cotação da moeda nativa (padrão: o próprio símbolo)

    @property
    def native_price_symbol(self) -> str:
        return self.native_price or self.native_symbol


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
            "0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf": Token("cbBTC", "BTC", 8),
        },
    ),
    "arbitrum": Chain(
        "arbitrum", "Arbitrum One", "ETH", 18, "evm", 42161, "https://arbiscan.io/address/",
        {
            "0xaf88d065e77c8cc2239327c5edb3a432268e5831": _usd("USDC", 6),
            "0xfd086bc7cd5c481dcc9c85ebe478a1c0b69fcbb9": _usd("USDT", 6),
            "0x82af49447d8a07e3bd95bd0d56f35241523fbab1": Token("WETH", "ETH", 18),
            "0x2f2a2543b76a4166549f7aab2e75bef0aefc5b0f": Token("WBTC", "BTC", 8),
            "0xff970a61a04b1ca14834a43f5de4533ebddb5cc8": _usd("USDC.e", 6),
            "0xda10009cbd5d07dd0cecc66161fc93d7c9000da1": _usd("DAI", 18),
            "0x912ce59144191c1204e64559fe8253a0e49e6548": Token("ARB", "ARB", 18),
        },
    ),
    "base": Chain(
        "base", "Base", "ETH", 18, "evm", 8453, "https://basescan.org/address/",
        {
            "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": _usd("USDC", 6),
            "0x4200000000000000000000000000000000000006": Token("WETH", "ETH", 18),
            "0xcbb7c0000ab88b473b1f5afd9ef808440eed33bf": Token("cbBTC", "BTC", 8),
        },
        source="routescan",
    ),
    "optimism": Chain(
        "optimism", "OP Mainnet", "ETH", 18, "evm", 10, "https://optimistic.etherscan.io/address/",
        {
            "0x0b2c639c533813f4aa9d7837caf62653d097ff85": _usd("USDC", 6),
            "0x94b008aa00579c1307b0ef2c499ad98a8ce58e58": _usd("USDT", 6),
            "0x4200000000000000000000000000000000000006": Token("WETH", "ETH", 18),
            "0x4200000000000000000000000000000000000042": Token("OP", "OP", 18),
            "0x68f180fcce6836688e9084f035309e29bf0a2095": Token("WBTC", "BTC", 8),
        },
        source="routescan",
    ),
    "avalanche": Chain(
        "avalanche", "Avalanche C-Chain", "AVAX", 18, "evm", 43114, "https://snowtrace.io/address/",
        {
            "0xb97ef9ef8734c71904d8002f8b6bc66dd9c48a6e": _usd("USDC", 6),
            "0x9702230a8ea53601f5cd2dc00fdbc13d4df4a8c7": _usd("USDT", 6),
            "0x49d5c2bdffac6ce2bfdb6640f4f80f226bc10bab": Token("WETH.e", "ETH", 18),
            "0x152b9d0fdc40c096757f570a51e494bd4b943e50": Token("BTC.b", "BTC", 8),
            "0x50b7545627a5162f82a992c33b87adc75187b52b": Token("WBTC.e", "BTC", 8),
        },
        source="routescan",
    ),
    "linea": Chain(
        "linea", "Linea", "ETH", 18, "evm", 59144, "https://lineascan.build/address/",
        {
            "0x176211869ca2b568f2a7d4ee941e073a821ee1ff": _usd("USDC", 6),
            "0xa219439258ca9da29e9cc4ce5596924745e12b93": _usd("USDT", 6),
            "0xe5d7c2a44ffddf6b295a15c148167daaaf5cf34f": Token("WETH", "ETH", 18),
        },
    ),
    "scroll": Chain(
        "scroll", "Scroll", "ETH", 18, "evm", 534352, "https://scrollscan.com/address/",
        {
            "0x06efdbff2a14a7c8e15944d1f4a48f9f95f663a4": _usd("USDC", 6),
            "0xf55bec9cafdbe8730f096aa55dad6d22d44099df": _usd("USDT", 6),
            "0x5300000000000000000000000000000000000004": Token("WETH", "ETH", 18),
        },
    ),
    "gnosis": Chain(
        "gnosis", "Gnosis", "XDAI", 18, "evm", 100, "https://gnosisscan.io/address/",
        {
            "0xddafbb505ad214d7b80b1f830fccc89b60fb7a83": _usd("USDC", 6),
            "0xe91d153e0b41518a2ce8dd3d7944fa863463a97d": _usd("WXDAI", 18),
            "0x6a023ccd1ff6f2045c3309768ead9e68f978f6e1": Token("WETH", "ETH", 18),
        },
        native_price="USD",
    ),
    "polygon": Chain(
        "polygon", "Polygon", "POL", 18, "evm", 137, "https://polygonscan.com/address/",
        {
            "0x3c499c542cef5e3811e1192ce70d8cc03d5c3359": _usd("USDC", 6),
            "0xc2132d05d31c914a87c6611c10748aeb04b58e8f": _usd("USDT", 6),
            "0x7ceb23fd6bc0add59e62ac25578270cff1b9f619": Token("WETH", "ETH", 18),
            "0x1bfd67037b42cf73acf2047067bd4f2c47d9bfd6": Token("WBTC", "BTC", 8),
            "0x2791bca1f2de4661ed88a30c99a7a9449aa84174": _usd("USDC.e", 6),
            "0x8f3cf7ad23cd3cadbd9735aff958023239c6a063": _usd("DAI", 18),
            "0x0d500b1d8e8ef31e21c99d1db9a6444d3adf1270": Token("WPOL", "POL", 18),
        },
    ),
    "bsc": Chain(
        "bsc", "BNB Chain", "BNB", 18, "evm", 56, "https://bscscan.com/address/",
        {
            "0x55d398326f99059ff775485246999027b3197955": _usd("USDT", 18),
            "0x8ac76a51cc950d9822d68b83fe1ad97b32cd580d": _usd("USDC", 18),
            "0x7130d2a12b9bcbfae4f2634d864a1ee1ce3ead9c": Token("BTCB", "BTC", 18),
            "0x2170ed0880ac9a755fd29b2688956bd959f933f8": Token("ETH", "ETH", 18),
        },
        source="routescan",
    ),
}

# Símbolos que golpistas imitam com contratos falsos (token com o nome certo, contrato errado).
IMITATED_SYMBOLS = {"USDT", "USDC", "DAI", "ETH", "WETH", "WBTC", "BTC", "BNB", "POL", "MATIC", "AVAX", "OP",
                    "ARB", "USDC.E", "USDT0", "USD₮"}

# Cotação: símbolo → (produto Coinbase para histórico longo, id CoinGecko)
PRICE_SOURCES: dict[str, tuple[str | None, str]] = {
    "BTC": ("BTC-USD", "bitcoin"),
    "ETH": ("ETH-USD", "ethereum"),
    "POL": ("POL-USD", "polygon-ecosystem-token"),
    "BNB": (None, "binancecoin"),
    "AVAX": ("AVAX-USD", "avalanche-2"),
    "OP": ("OP-USD", "optimism"),
    "ARB": ("ARB-USD", "arbitrum"),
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
    if chain.source == "routescan":
        # O plano grátis do Etherscan não cobre Base, OP, Avalanche e BNB; o Routescan cobre sem chave.
        # Com chave paga do Etherscan, ele vira a segunda opção.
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
        from app.modules.crypto.xpub import is_xpub

        if is_xpub(address):
            return address
        candidate = address.lower() if address.lower().startswith("bc1") else address
        if not BTC_ADDRESS.match(candidate):
            raise ValueError("Endereço Bitcoin inválido: use um endereço (bc1…, 1…, 3…) ou a chave pública xpub/ypub/zpub.")
        return candidate
    if not EVM_ADDRESS.match(address):
        raise ValueError("Endereço inválido: deve começar com 0x e ter 42 caracteres.")
    return address.lower()
