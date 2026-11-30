import asyncio

import httpx
import pytest
from app.website.checker import (
    UnsafeURL,
    classify_host,
    inspect_candidate,
    parse_url,
    safe_ip,
)


class InlineBody(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield "<h1>Кафе Пример</h1><p>Липецк, ул. Ленина, 4</p>".encode()


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/hosts",
        "http://localhost",
        "http://abc.internal",
        "https://id:pw@example.com",
        "http://example.com:8080",
    ],
)
def test_rejects_unsupported_urls(url):
    with pytest.raises(UnsafeURL):
        parse_url(url)


@pytest.mark.parametrize(
    "ip",
    [
        "127.1.1.1",
        "192.168.10.1",
        "169.254.169.254",
        "10.1.3.4",
        "::1",
        "::ffff:127.0.0.1",
        "fe80::1",
        "fc00::1",
        "64:ff9b::a01:101",
        "224.0.0.1",
    ],
)
def test_rejects_non_public_addresses(ip):
    assert not safe_ip(ip)


def test_public_connection_keeps_host_and_tls_names():
    async def resolver(host, port):
        assert (host, port) == ("cafe.example.com", 443)
        return ["1.1.1.1"]

    def reply(request):
        assert request.url.host == "1.1.1.1"
        assert request.headers["Host"] == "cafe.example.com"
        assert request.extensions["sni_hostname"] == "cafe.example.com"
        return httpx.Response(
            200, headers={"Content-Type": "text/html"}, stream=InlineBody()
        )

    result = asyncio.run(
        inspect_candidate(
            "https://cafe.example.com/#fragment",
            "Кафе Пример",
            "Ленина, 4",
            resolver=resolver,
            transport=httpx.MockTransport(reply),
        )
    )
    assert result["access_status"] == "REACHABLE"
    assert result["site_kind"] == "OWN_DOMAIN_CANDIDATE"
    assert result["final_url"] == "https://cafe.example.com/"
    assert result["evidence"] == {"name_match": True, "address_match": True}


def test_each_redirect_requires_public_resolution():
    requested = []

    async def resolver(host, port):
        return ["1.1.1.1"] if host == "example.com" else ["1.1.1.1", "127.0.0.1"]

    def reply(request):
        requested.append(request.headers["Host"])
        return httpx.Response(302, headers={"Location": "https://second.example.com/"})

    result = asyncio.run(
        inspect_candidate(
            "https://example.com/",
            "",
            None,
            resolver=resolver,
            transport=httpx.MockTransport(reply),
        )
    )
    assert requested == ["example.com"]
    assert result["access_status"] == "BLOCKED"
    assert result["evidence"]["reason"] == "non_public_dns"


def test_redirect_loop_is_bounded():
    requests = []

    async def resolver(host, port):
        return ["1.1.1.1"]

    def reply(request):
        requests.append(request)
        return httpx.Response(302, headers={"Location": "/again"})

    result = asyncio.run(
        inspect_candidate(
            "https://example.com",
            "",
            None,
            resolver=resolver,
            transport=httpx.MockTransport(reply),
        )
    )
    assert result["evidence"]["reason"] == "redirect_limit"
    assert len(requests) == 4


def test_domain_suffix_matches_boundaries():
    assert classify_host("m.vk.com") == "SOCIAL"
    assert classify_host("vk.com.example.org") == "OWN_DOMAIN_CANDIDATE"
    assert classify_host("lipetsk.2gis.ru") == "DIRECTORY"
    assert classify_host("belov-partsru.clients.site") == "HOSTED_BUSINESS_PAGE"
