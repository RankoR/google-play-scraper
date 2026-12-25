"""Proxies and certificates, with real connections to local servers."""

import asyncio
import base64

import httpx
import pytest

from google_play_scraper import GooglePlayClient, NetworkError

TUNNEL = "CONNECT play.google.com:443 HTTP/1.1"


@pytest.fixture(params=[False, True], ids=["sync", "async"])
def suggest(request, local_play):
    """Makes one call with a new client."""

    def call(**options):
        client = GooglePlayClient(**options)
        if not request.param:
            with client:
                return client.suggest("term")

        async def run():
            async with client:
                return await client.asuggest("term")

        return asyncio.run(run())

    call.use_async = request.param
    return call


def address(proxy, user="", scheme="http"):
    return f"{scheme}://{user}127.0.0.1:{proxy.port}"


@pytest.mark.parametrize("key", ["https", "https://", "all", "all://"])
@pytest.mark.parametrize("no_proxy", ["play.google.com", "*"])
def test_a_given_proxy_is_always_used(suggest, local_play, monkeypatch, key, no_proxy):
    monkeypatch.setenv("NO_PROXY", no_proxy)
    proxies = {key: address(local_play.proxy)}
    assert suggest(proxies=proxies, verify_ssl=False) == ["term"]
    assert local_play.proxy.tunnels == [(TUNNEL, None)]
    assert local_play.direct_connections == 0


def test_the_entry_for_https_comes_first(suggest, local_play):
    unused = "http://127.0.0.1:1"
    proxies = {"all": unused, "https": address(local_play.proxy), "http": unused}
    assert suggest(proxies=proxies, verify_ssl=False) == ["term"]


def test_a_given_proxy_replaces_the_one_of_the_environment(suggest, local_play, monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    assert suggest(proxies={"all": address(local_play.proxy)}, verify_ssl=False) == ["term"]


@pytest.mark.parametrize("proxies", [None, {}])
def test_the_environment_counts_without_a_given_proxy(
    suggest, local_play, monkeypatch, proxies
):
    monkeypatch.setenv("HTTPS_PROXY", address(local_play.proxy))
    assert suggest(proxies=proxies, verify_ssl=False) == ["term"]
    assert local_play.proxy.tunnels == [(TUNNEL, None)]
    monkeypatch.setenv("NO_PROXY", "play.google.com")
    assert suggest(proxies=proxies, verify_ssl=False) == ["term"]
    assert (len(local_play.proxy.tunnels), local_play.direct_connections) == (1, 1)


def test_the_proxy_gets_its_password(suggest, local_play):
    proxies = {"https": address(local_play.proxy, "user:secret@")}
    assert suggest(proxies=proxies, verify_ssl=False) == ["term"]
    credentials = base64.b64encode(b"user:secret").decode()
    assert local_play.proxy.tunnels == [(TUNNEL, f"Basic {credentials}")]


def test_a_request_is_not_repeated_after_a_certificate_error(suggest, local_play):
    with pytest.raises(NetworkError, match="certificate verify failed"):
        suggest(retries=2)
    assert local_play.direct_connections == 1
    with pytest.raises(NetworkError, match="certificate verify failed"):
        suggest(retries=2, proxies={"https": address(local_play.proxy)})
    assert len(local_play.proxy.tunnels) == 1


@pytest.mark.parametrize("through", ["nothing", "a proxy", "a proxy with its own certificate"])
def test_an_unknown_certificate_needs_verify_ssl_false(
    suggest, local_play, monkeypatch, authority, tmp_path, through
):
    proxies = {
        "nothing": None,
        "a proxy": {"https": address(local_play.proxy)},
        "a proxy with its own certificate": {
            "https": address(local_play.tls_proxy, scheme="https")
        },
    }[through]
    with pytest.raises(NetworkError, match="ConnectError: .*certificate verify failed"):
        suggest(proxies=proxies)
    assert local_play.requests == 0
    if httpx.__version__ == "0.27.0" and suggest.use_async and "its own" in through:
        pytest.skip("this httpx always checks the certificate of a proxy in asynchronous calls")
    assert suggest(proxies=proxies, verify_ssl=False) == ["term"]

    # A certificate of the environment is trusted, although a given proxy takes nothing else
    # from there.
    authority.cert_pem.write_to_path(tmp_path / "authority.pem")
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "authority.pem"))
    assert suggest(proxies=proxies) == ["term"]
