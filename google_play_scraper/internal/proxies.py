"""The proxies that a caller gives, in the form that `requests` uses."""

from collections.abc import Mapping
from typing import Any, Dict, Optional

import httpx


def read_proxies(proxies: Optional[Mapping[str, str]]) -> Optional[httpx.Proxy]:
    """Returns the proxy for the requests to Google Play, which all use https.

    An entry that is not understood must not mean a connection without the proxy. An
    address can hold a password, so no error shows one.
    """
    if proxies is None:
        return None
    if not isinstance(proxies, Mapping):
        raise ValueError("proxies must be a dictionary such as {'https': 'http://host:port'}")
    found: Dict[str, httpx.Proxy] = {}
    for key, address in proxies.items():
        scheme = key.removesuffix("://") if isinstance(key, str) else None
        if scheme not in ("http", "https", "all"):
            raise ValueError("proxies has an unknown key: use only 'http', 'https' and 'all'")
        if scheme in found:
            raise ValueError(f"proxies has two entries for {scheme!r}")
        proxy = _read_proxy(address)
        if proxy is None:
            raise ValueError(
                f"proxies[{key!r}] must be an address such as 'http://user:password@host:port'"
            )
        found[scheme] = proxy
    if found and not found.keys() & {"https", "all"}:
        raise ValueError("proxies needs an entry for 'https' or 'all': Google Play uses only https")
    return found.get("https", found.get("all"))


def _read_proxy(address: Any) -> Optional[httpx.Proxy]:
    try:
        proxy = httpx.Proxy(address)
    except (httpx.InvalidURL, TypeError, ValueError):
        return None
    return proxy if proxy.url.host else None
