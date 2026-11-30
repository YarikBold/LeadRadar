"""Fetch one candidate safely and report technical observations without inferring ownership."""

import asyncio
import ipaddress
import re
import socket
from html.parser import HTMLParser

import httpx

SOCIAL = {
    "vk.com",
    "vk.ru",
    "vkontakte.ru",
    "ok.ru",
    "t.me",
    "telegram.me",
    "instagram.com",
    "facebook.com",
    "rutube.ru",
    "youtube.com",
    "dzen.ru",
    "wa.me",
    "whatsapp.com",
}
DIRECTORIES = {
    "2gis.ru",
    "2gis.com",
    "yandex.ru",
    "yandex.com",
    "yandex.by",
    "ya.ru",
    "google.com",
    "goo.gl",
    "flamp.ru",
    "zoon.ru",
    "yell.ru",
    "avito.ru",
    "orgpage.ru",
    "rting.ru",
    "openstreetmap.org",
    "tripadvisor.ru",
    "afisha.ru",
    "spravker.ru",
    "spravkainform.ru",
    "urbanplaces.su",
    "totadres.ru",
    "jsprav.ru",
    "prodoctorov.ru",
    "prodoktorov.ru",
    "rusprofile.ru",
    "checko.ru",
    "tbank.ru",
    "sberbank.ru",
    "wildberries.ru",
    "ozon.ru",
    "flowwow.com",
    "taplink.cc",
    "taplink.ru",
    "linktr.ee",
    "business.site",
}
MAX_BYTES = 192_000
MAX_REDIRECTS = 3
POOL = asyncio.Semaphore(2)


class UnsafeURL(ValueError):
    pass


def parse_url(value):
    try:
        url = httpx.URL(value)
    except httpx.InvalidURL as exc:
        raise UnsafeURL("invalid_url") from exc
    if len(value) > 2048 or any(ord(char) < 32 for char in value):
        raise UnsafeURL("invalid_url")
    if url.scheme not in {"https", "http"} or not url.host or url.userinfo:
        raise UnsafeURL("scheme_host_or_credentials")
    expected = 443 if url.scheme == "https" else 80
    if url.port is not None and url.port != expected:
        raise UnsafeURL("port_not_allowed")
    host = url.raw_host.decode("ascii").rstrip(".").lower()
    if ("." not in host and ":" not in host) or host.endswith(
        (".localhost", ".local", ".internal", ".invalid", ".onion", ".test")
    ):
        raise UnsafeURL("local_hostname")
    return url.copy_with(fragment=None)


def classify_host(host):
    host = host.lower().strip(".")
    for kind, known in (("SOCIAL", SOCIAL), ("DIRECTORY", DIRECTORIES)):
        if any(host == domain or host.endswith("." + domain) for domain in known):
            return kind
    if any(
        host == domain or host.endswith("." + domain)
        for domain in ("clients.site", "tilda.ws", "wordpress.com", "wixsite.com")
    ):
        return "HOSTED_BUSINESS_PAGE"
    return "OWN_DOMAIN_CANDIDATE"


def safe_ip(value):
    ip = ipaddress.ip_address(value)
    if isinstance(ip, ipaddress.IPv6Address) and (
        ip.ipv4_mapped
        or ip.sixtofour
        or ip.teredo
        or ip in ipaddress.ip_network("64:ff9b::/96")
        or ip in ipaddress.ip_network("64:ff9b:1::/48")
    ):
        return False
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or ip.is_unspecified)


async def resolve_public(host, port):
    entries = await asyncio.get_running_loop().getaddrinfo(
        host, port, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM
    )
    addresses = sorted({entry[4][0] for entry in entries})
    if not addresses or any(not safe_ip(address) for address in addresses):
        raise UnsafeURL("non_public_dns")
    return addresses


class PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []

    def handle_starttag(self, tag, _attrs):
        if tag in {"script", "style", "template"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if self.skip and tag in {"script", "style", "template"}:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def tokens(value):
    return re.findall(r"[a-zа-я0-9]+", value.casefold().replace("ё", "е"))


def match_page(content, name, address):
    parser = PageText()
    parser.feed(content)
    words = tokens(" ".join(parser.parts))
    name_words = tokens(name)
    address_words = tokens(address or "")
    text = " " + " ".join(words) + " "
    named = bool(name_words) and " " + " ".join(name_words) + " " in text
    ignored = {
        "ул",
        "улица",
        "проспект",
        "пр",
        "проезд",
        "площадь",
        "дом",
        "д",
        "липецк",
    }
    informative = [word for word in address_words if word not in ignored]
    address_match = any(
        word.isdigit() or any(char.isdigit() for char in word) for word in informative
    ) and (len(informative) >= 2 and " " + " ".join(informative) + " " in text)
    return {"name_match": named, "address_match": address_match}


async def inspect_candidate(
    value, name, address, *, resolver=resolve_public, transport=None
):
    observed = {
        "candidate_url": value,
        "final_url": None,
        "site_kind": "UNKNOWN",
        "access_status": "BLOCKED",
        "http_status": None,
        "evidence": {},
    }
    try:
        async with (
            asyncio.timeout(12),
            POOL,
            httpx.AsyncClient(
                trust_env=False,
                transport=transport,
                follow_redirects=False,
                limits=httpx.Limits(max_keepalive_connections=0),
                timeout=httpx.Timeout(5.0, connect=3.0),
            ) as client,
        ):
            url = parse_url(value)
            for redirects in range(MAX_REDIRECTS + 1):
                port = url.port or (443 if url.scheme == "https" else 80)
                host = url.raw_host.decode("ascii")
                addresses = await resolver(host, port)
                if not addresses or any(not safe_ip(item) for item in addresses):
                    raise UnsafeURL("non_public_dns")
                observed["final_url"] = str(url)
                observed["site_kind"] = classify_host(host)
                # The connection targets the screened address. Host and TLS name remain the URL host.
                pinned = url.copy_with(host=addresses[0])
                async with client.stream(
                    "GET",
                    pinned,
                    extensions={"sni_hostname": host},
                    headers={
                        "Host": url.netloc.decode("ascii"),
                        "Accept-Encoding": "identity",
                        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
                        "User-Agent": "LeadRadar-RU website check (+https://github.com/YarikBold/LeadRadar)",
                    },
                ) as response:
                    observed["http_status"] = response.status_code
                    if response.is_redirect and response.headers.get("location"):
                        if redirects == MAX_REDIRECTS:
                            raise UnsafeURL("redirect_limit")
                        url = parse_url(str(url.join(response.headers["location"])))
                        continue
                    observed["access_status"] = (
                        "REACHABLE" if response.is_success else "HTTP_ERROR"
                    )
                    content_type = response.headers.get("content-type", "").lower()
                    if (
                        response.is_success
                        and "html" in content_type
                        and response.headers.get("content-encoding", "identity")
                        == "identity"
                    ):
                        content = bytearray()
                        async for chunk in response.aiter_raw(chunk_size=16384):
                            content.extend(chunk[: MAX_BYTES - len(content)])
                            if len(content) >= MAX_BYTES:
                                break
                        observed["evidence"] = match_page(
                            content.decode(
                                response.encoding or "utf-8", errors="replace"
                            ),
                            name,
                            address,
                        )
                    return observed
    except UnsafeURL as error:
        observed["access_status"] = "BLOCKED"
        observed["evidence"] = {"reason": str(error)}
    except (TimeoutError, httpx.HTTPError, OSError, UnicodeError, LookupError) as error:
        observed["access_status"] = "UNAVAILABLE_FROM_CHECKER"
        observed["evidence"] = {"reason": type(error).__name__}
    return observed
