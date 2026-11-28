import httpx
import pytest

from app.security import UnsafeTarget, allowed_hosts, block_reason, check_target, resolve_redirects

E = allowed_hosts("localhost:8001,127.0.0.1,shop.example.test")


def resolver(*ips):
    return lambda host, port, proto=0: [(2, 1, 6, "", (ip, port)) for ip in ips]


PUBLIC = resolver("93.184.216.34")


def bad(url, res=PUBLIC):
    with pytest.raises(UnsafeTarget):
        check_target(url, E, res)


def test_parse_allowlist():
    assert allowed_hosts("A.test, b.test:8443,,") == [("a.test", None), ("b.test", 8443)]
    assert allowed_hosts("") == []


def test_empty_allowlist_blocks_everything():
    with pytest.raises(UnsafeTarget):
        check_target("https://shop.example.test/", [], PUBLIC)


def test_scheme_and_credentials_rejected():
    for u in ("ftp://shop.example.test/", "file:///etc/passwd", "javascript:alert(1)",
              "https://user:pw@shop.example.test/", "https:///x"):
        bad(u)


def test_host_must_be_allowlisted():
    bad("https://evil.test/")
    bad("https://shop.example.test.evil.test/")
    bad("https://notshop.example.test/")
    bad("http://2130706433/")


def test_domain_entry_allows_exact_and_subdomain():
    assert check_target("https://shop.example.test/a", E, PUBLIC)
    assert check_target("https://www.shop.example.test/", E, PUBLIC)


def test_ports_need_explicit_entry():
    assert check_target("http://localhost:8001/", E, resolver("127.0.0.1"))
    bad("http://localhost:9999/", resolver("127.0.0.1"))
    bad("https://shop.example.test:8443/")


def test_domain_resolving_to_private_or_metadata_is_blocked():
    for ip in ("10.0.0.5", "192.168.1.9", "169.254.169.254", "127.0.0.1", "::1", "::ffff:127.0.0.1"):
        bad("https://shop.example.test/", resolver(ip))


def test_mixed_public_and_private_answers_are_blocked():
    bad("https://shop.example.test/", resolver("93.184.216.34", "10.0.0.5"))


def test_unresolvable_host_is_blocked():
    def boom(*a, **k):
        raise OSError("nxdomain")
    bad("https://shop.example.test/", boom)


def test_local_entries_allow_loopback_only_when_named_exactly():
    assert check_target("http://localhost:8001/", E, resolver("127.0.0.1", "::1"))
    assert check_target("http://127.0.0.1/", E, PUBLIC)


def test_block_reason_navigation_vs_subresource():
    assert block_reason("https://www.google-analytics.com/c", False, E, PUBLIC) is None
    assert block_reason("https://www.google-analytics.com/c", True, E, PUBLIC)
    assert block_reason("http://169.254.169.254/latest/meta-data", False, E, PUBLIC)
    assert block_reason("http://127.0.0.1:9000/x", False, E, PUBLIC)
    assert block_reason("https://tracker.test/p", False, E, resolver("10.1.1.1"))
    assert block_reason("data:text/plain,hi", True, E, PUBLIC) is None
    assert block_reason("ftp://x.test/f", False, E, PUBLIC)


def test_block_reason_allows_own_local_subresources():
    assert block_reason("http://localhost:8001/app.js", False, E, resolver("127.0.0.1")) is None


def chain(routes):
    def handler(request):
        status, loc = routes[request.url.path]
        return httpx.Response(status, headers={"location": loc} if loc else {})
    return httpx.MockTransport(handler)


def test_redirect_to_allowed_host_is_followed_with_relative_location():
    t = chain({"/a": (302, "/b"), "/b": (301, "https://www.shop.example.test/c"), "/c": (200, None)})
    assert resolve_redirects("https://shop.example.test/a", E, PUBLIC, t) == "https://www.shop.example.test/c"


def test_redirect_to_disallowed_or_private_host_is_refused():
    for loc in ("https://evil.test/x", "http://169.254.169.254/latest", "http://127.0.0.1:9000/"):
        t = chain({"/a": (302, loc)})
        with pytest.raises(UnsafeTarget):
            resolve_redirects("https://shop.example.test/a", E, PUBLIC, t)


def test_redirect_loop_is_refused():
    t = chain({"/a": (302, "/a")})
    with pytest.raises(UnsafeTarget):
        resolve_redirects("https://shop.example.test/a", E, PUBLIC, t)


def test_unreachable_target_is_refused():
    def boom(request):
        raise httpx.ConnectError("down")
    with pytest.raises(UnsafeTarget):
        resolve_redirects("https://shop.example.test/", E, PUBLIC, httpx.MockTransport(boom))