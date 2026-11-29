import hashlib
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

import tldextract
from playwright.sync_api import sync_playwright

from app.collector.trackers import classify_host
from app.models import (
    CookieEvidence,
    FormEvidence,
    FormField,
    LinkEvidence,
    PageSignals,
    PolicyEvidence,
    RequestEvidence,
    ScanEvidence,
)
from app.security import install_guard, resolve_redirects

_tld = tldextract.TLDExtract(suffix_list_urls=())

LINK_KINDS = {
    "cookie_settings": ("cookie settings", "cookie preferences", "manage cookies",
                        "privacy settings", "manage preferences", "consent preferences"),
    "privacy_policy": ("privacy",),
    "grievance": ("grievance",),
    "contact": ("contact",),
    "terms": ("terms",),
    "cookie_policy": ("cookie",),
    "unsubscribe": ("unsubscribe",),
    "data_rights": ("your rights", "delete account", "delete my data", "data request", "data principal"),
}

KEEP_HEADERS = {"strict-transport-security", "content-security-policy",
                "x-content-type-options", "referrer-policy"}

LINKS_JS = """() => [...document.querySelectorAll('a[href]')].map(a => ({
  text: (a.innerText || a.getAttribute('aria-label') || '').trim().slice(0, 120),
  href: a.href}))"""

FORMS_JS = """() => [...document.forms].map(f => ({
  action: f.action, method: f.method || 'get',
  fields: [...f.elements].filter(e => e.name || e.id).map(e => {
    let label = '';
    if (e.labels && e.labels.length) label = e.labels[0].innerText.trim();
    else if (e.closest && e.closest('label')) label = e.closest('label').innerText.trim();
    return {name: e.name || e.id, type: e.type || e.tagName.toLowerCase(),
            autocomplete: e.autocomplete || '', required: !!e.required,
            checked: !!e.checked, label: label.slice(0, 200)};
  })}))"""

SIGNALS_JS = r"""() => {
  const q = s => [...document.querySelectorAll(s)];
  const text = (document.body.innerText || '').slice(0, 200000);
  return {
    html_lang: document.documentElement.lang || '',
    hreflang: q('link[hreflang],a[hreflang]').map(e => e.getAttribute('hreflang')),
    dob_inputs: q('input').filter(i =>
      /(^|[^a-z])(dob|birth|birthday|age)([^a-z]|$)/i.test((i.name || '') + ' ' + (i.id || '') + ' ' + (i.placeholder || ''))).length,
    age_text: /(are you|must be|at least|over|above)\s+(18|eighteen)|18\+|date of birth/i.test(text)
  };
}"""


def reg_domain(host: str) -> str:
    ext = _tld(host)
    return getattr(ext, "top_domain_under_public_suffix", None) or ext.registered_domain or host


def classify(text: str, href: str) -> str:
    s = f"{text} {href}".lower()
    for kind, keys in LINK_KINDS.items():
        if any(k in s for k in keys):
            return kind
    return ""


def collect(url: str, extra_first_party: tuple[str, ...] = (), settle_ms: int = 4000) -> ScanEvidence:
    final_target = resolve_redirects(url)
    first_party = {reg_domain(urlparse(url).hostname), *extra_first_party}
    notes: list[str] = []
    requests: list[RequestEvidence] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(locale="en-IN", timezone_id="Asia/Kolkata")
        guard = install_guard(ctx)
        page = ctx.new_page()

        def on_request(r):
            host = urlparse(r.url).hostname
            if not host:
                return
            d = reg_domain(host)
            requests.append(RequestEvidence(
                url=r.url[:500], host=host, registrable_domain=d,
                resource_type=r.resource_type, third_party=d not in first_party,
                tracker_category=classify_host(host) or ""))

        page.on("request", on_request)
        resp = page.goto(final_target, wait_until="load", timeout=45000)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            notes.append("networkidle not reached within 10s")
        page.wait_for_timeout(settle_ms)
        page.remove_listener("request", on_request)

        sig = page.evaluate(SIGNALS_JS)
        headers = {k.lower(): v[:200] for k, v in (resp.headers.items() if resp else [])
                   if k.lower() in KEEP_HEADERS}
        signals = PageSignals(https=page.url.startswith("https://"), headers=headers, **sig)

        cookies = [CookieEvidence(
            name=c["name"], domain=c["domain"], secure=c["secure"], http_only=c["httpOnly"],
            same_site=c.get("sameSite", "None"),
            expires=None if c["expires"] == -1 else c["expires"],
            third_party=reg_domain(c["domain"].lstrip(".")) not in first_party)
            for c in ctx.cookies()]

        seen, links = set(), []
        for a in page.evaluate(LINKS_JS):
            kind = classify(a["text"], a["href"])
            if kind and (kind, a["href"]) not in seen:
                seen.add((kind, a["href"]))
                links.append(LinkEvidence(text=a["text"], href=a["href"], kind=kind))

        forms = []
        for f in page.evaluate(FORMS_JS):
            fields = [FormField(**x) for x in f["fields"]]
            forms.append(FormEvidence(action=f["action"], method=f["method"], fields=fields,
                                      has_checkbox=any(x.type == "checkbox" for x in fields)))

        title, final_url = page.title(), page.url

        policy = None
        candidates = [l for l in links if l.kind == "privacy_policy"]
        candidates.sort(key=lambda l: reg_domain(urlparse(l.href).hostname or "") not in first_party)
        if candidates:
            pp = ctx.new_page()
            try:
                pp.goto(candidates[0].href, wait_until="domcontentloaded", timeout=30000)
                pp.wait_for_timeout(2000)
                text = pp.inner_text("body")[:300000]
                policy = PolicyEvidence(url=pp.url, text=text,
                                        sha256=hashlib.sha256(text.encode()).hexdigest())
            except Exception as e:
                notes.append(f"policy fetch failed: {e}")
            finally:
                pp.close()
        else:
            notes.append("no privacy policy link found on landing page")

        guard.check()
        notes.extend(sorted(set(guard.blocked))[:5])
        browser.close()

    return ScanEvidence(
        scan_id=uuid.uuid4().hex[:12], target_url=url, final_url=final_url, title=title,
        collected_at=datetime.now(timezone.utc), requests=requests, cookies=cookies,
        forms=forms, links=links, policy=policy, notes=notes, signals=signals)