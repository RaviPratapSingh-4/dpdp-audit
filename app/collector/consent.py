import re
from urllib.parse import urlparse

from playwright.sync_api import Page, sync_playwright

from app.collector.collect import reg_domain
from app.collector.trackers import classify_host
from app.security import install_guard, resolve_redirects
from app.models import ConsentRun, CookieEvidence, RequestEvidence

ACCEPT_RE = re.compile(
    r"^\s*(accept( all)?( cookies)?|allow( all)?( cookies)?|i agree|agree|got it|ok(ay)?|"
    r"yes,? i accept|accept (&|and) continue)\s*$", re.I)
REJECT_RE = re.compile(
    r"^\s*(reject( all)?( cookies)?|decline( all)?|deny( all)?|refuse|"
    r"only (strictly )?(necessary|essential)( cookies)?|(necessary|essential) (cookies )?only|"
    r"continue without accepting|no,? thanks)\s*$", re.I)


def find_button(page: Page, rx: re.Pattern):
    for frame in page.frames:
        for role in ("button", "link"):
            try:
                loc = frame.get_by_role(role, name=rx)
                n = loc.count()
            except Exception:
                continue
            for i in range(min(n, 5)):
                el = loc.nth(i)
                try:
                    if el.is_visible():
                        return el, (el.inner_text() or "").strip()[:60]
                except Exception:
                    continue
    return None, ""


def run_one(url: str, action: str, first_party: set[str], settle_ms: int = 5000) -> ConsentRun:
    reqs: list[RequestEvidence] = []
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
            reqs.append(RequestEvidence(
                url=r.url[:500], host=host, registrable_domain=d, resource_type=r.resource_type,
                third_party=d not in first_party, tracker_category=classify_host(host) or ""))

        page.on("request", on_request)
        page.goto(url, wait_until="load", timeout=45000)
        page.wait_for_timeout(6000)

        acc_el, acc_label = find_button(page, ACCEPT_RE)
        rej_el, rej_label = find_button(page, REJECT_RE)
        target = acc_el if action == "accept" else rej_el
        pre = len(reqs)
        clicked = False
        if target:
            try:
                target.click(timeout=5000)
                clicked = True
            except Exception:
                pass
        page.wait_for_timeout(settle_ms)

        for r in reqs[:pre]:
            r.phase = "pre_interaction"
        for r in reqs[pre:]:
            r.phase = f"post_{action}"
        guard.check()
        cookies = [CookieEvidence(
            name=c["name"], domain=c["domain"], secure=c["secure"], http_only=c["httpOnly"],
            same_site=c.get("sameSite", "None"),
            expires=None if c["expires"] == -1 else c["expires"],
            third_party=reg_domain(c["domain"].lstrip(".")) not in first_party,
            phase=f"post_{action}") for c in ctx.cookies()]
        browser.close()

    return ConsentRun(
        action=action, banner_found=bool(acc_el or rej_el),
        accept_first_layer=acc_el is not None, reject_first_layer=rej_el is not None,
        accept_label=acc_label, reject_label=rej_label, clicked=clicked,
        pre_click_requests=reqs[:pre], post_click_requests=reqs[pre:], cookies=cookies)


def run_consent_tests(url: str, extra_first_party: tuple[str, ...] = ()) -> list[ConsentRun]:
    final_target = resolve_redirects(url)
    first_party = {reg_domain(urlparse(url).hostname), *extra_first_party}
    return [run_one(final_target, a, first_party) for a in ("accept", "reject")]