import ipaddress
import os
import socket
from urllib.parse import urljoin, urlsplit

import httpx
from dotenv import load_dotenv

DEFAULT_ALLOWED = "localhost:8001,127.0.0.1:8001"
SAFE_SCHEMES = {"data", "blob", "about"}


class UnsafeTarget(ValueError):
    """The URL is not an allowed scan target."""


def allowed_hosts(raw: str | None = None) -> list[tuple[str, int | None]]:
    """Parse SCAN_ALLOWED_HOSTS ("host" or "host:port", comma separated). Empty means nothing is allowed."""
    if raw is None:
        load_dotenv()
        raw = os.getenv("SCAN_ALLOWED_HOSTS", DEFAULT_ALLOWED)
    out = []
    for item in raw.split(","):
        host, _, port = item.strip().lower().partition(":")
        if host:
            out.append((host, int(port) if port else None))
    return out


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _host_port(url: str) -> tuple[str, int, str]:
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise UnsafeTarget("only http and https URLs are allowed")
    if parts.username or parts.password:
        raise UnsafeTarget("URLs with credentials are not allowed")
    host = (parts.hostname or "").rstrip(".")
    if not host:
        raise UnsafeTarget("URL has no host")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as e:
        raise UnsafeTarget("invalid port") from e
    return host, port, parts.scheme


def _entry_for(host: str, port: int, entries):
    """Return (entry_host, exact) for the allowlist entry matching host and port, else None."""
    for eh, ep in entries:
        exact = host == eh
        sub = not _is_ip(eh) and eh != "localhost" and host.endswith("." + eh)
        if (exact or sub) and (port == ep if ep is not None else port in (80, 443)):
            return eh, exact
    return None


def _addresses(host: str, port: int, resolver) -> set:
    if _is_ip(host):
        return {ipaddress.ip_address(host)}
    try:
        infos = resolver(host, port, proto=socket.IPPROTO_TCP)
        ips = {ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos}
    except (OSError, ValueError) as e:
        raise UnsafeTarget(f"cannot resolve {host}") from e
    if not ips:
        raise UnsafeTarget(f"cannot resolve {host}")
    return ips


def _require_public(host: str, port: int, resolver, local_ok: bool) -> None:
    for ip in _addresses(host, port, resolver):
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global and not local_ok:
            raise UnsafeTarget(f"{host} resolves to a non-public address ({ip})")


def _local_ok(host: str, hit) -> bool:
    """Loopback or private addresses are allowed only for an allowlist entry that names localhost or an IP literal."""
    return bool(hit and hit[1] and (host == "localhost" or _is_ip(host)))


def check_target(url: str, entries=None, resolver=socket.getaddrinfo) -> str:
    """Validate a scan target: scheme, no credentials, allowlisted host and port, public address."""
    entries = allowed_hosts() if entries is None else entries
    host, port, _ = _host_port(url)
    hit = _entry_for(host, port, entries)
    if hit is None:
        raise UnsafeTarget(f"{host}:{port} is not in SCAN_ALLOWED_HOSTS")
    _require_public(host, port, resolver, _local_ok(host, hit))
    return url.strip()


def block_reason(url: str, main_frame: bool, entries=None, resolver=socket.getaddrinfo) -> str | None:
    """Why a browser request must be blocked, or None. Page navigations must be allowlisted targets;
    subresources (third-party trackers included) only need to resolve to public addresses."""
    if urlsplit(url).scheme in SAFE_SCHEMES:
        return None
    entries = allowed_hosts() if entries is None else entries
    try:
        if main_frame:
            check_target(url, entries, resolver)
        else:
            host, port, _ = _host_port(url)
            _require_public(host, port, resolver, _local_ok(host, _entry_for(host, port, entries)))
    except UnsafeTarget as e:
        return str(e)
    return None


def resolve_redirects(url: str, entries=None, resolver=socket.getaddrinfo, transport=None, max_hops: int = 10) -> str:
    """Follow HTTP redirects by hand, validating every hop with check_target. Returns the final URL.
    Browsers follow redirects outside Playwright's request routing, so hops are checked before browsing."""
    entries = allowed_hosts() if entries is None else entries
    cur = check_target(url, entries, resolver)
    headers = {"User-Agent": "dpdp-audit/0.1 (readiness scan)"}
    with httpx.Client(follow_redirects=False, timeout=10.0, transport=transport, headers=headers) as c:
        for _ in range(max_hops):
            try:
                with c.stream("GET", cur) as r:
                    status, loc = r.status_code, r.headers.get("location")
            except httpx.HTTPError as e:
                raise UnsafeTarget(f"cannot reach {cur} ({type(e).__name__})") from e
            if status in (301, 302, 303, 307, 308) and loc:
                cur = check_target(urljoin(cur, loc), entries, resolver)
                continue
            return cur
    raise UnsafeTarget("too many redirects")


class Guard:
    """Blocks unsafe browser requests and audits main-frame navigations, redirect hops included."""

    def __init__(self, context, entries=None, resolver=socket.getaddrinfo):
        self.entries = allowed_hosts() if entries is None else entries
        self.resolver = resolver
        self.blocked: list[str] = []
        self.violations: list[str] = []
        self._cache: dict = {}
        context.route("**/*", self._route)
        context.on("request", self._audit)

    @staticmethod
    def _is_main(req) -> bool:
        try:
            return bool(req.is_navigation_request() and req.frame.parent_frame is None)
        except Exception:
            return False

    def _reason(self, url: str, main: bool) -> str | None:
        parts = urlsplit(url)
        key = (parts.scheme, parts.hostname, parts.port, main)
        if key not in self._cache:
            self._cache[key] = block_reason(url, main, self.entries, self.resolver)
        return self._cache[key]

    def _route(self, route):
        req = route.request
        reason = self._reason(req.url, self._is_main(req))
        if reason:
            self.blocked.append(f"blocked {req.url[:120]}: {reason}")
            route.abort("blockedbyclient")
        else:
            route.continue_()

    def _audit(self, req):
        if self._is_main(req):
            reason = self._reason(req.url, True)
            if reason:
                self.violations.append(f"navigation to {req.url[:120]}: {reason}")

    def check(self) -> None:
        """Raise if the browser was sent to a disallowed target (for example by a redirect); discard the evidence."""
        if self.violations:
            raise UnsafeTarget(self.violations[0])


def install_guard(context, entries=None, resolver=socket.getaddrinfo) -> Guard:
    return Guard(context, entries, resolver)