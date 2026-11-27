from datetime import datetime, timezone

from app.models import (ConsentRun, FormEvidence, FormField, PageSignals, RequestEvidence, ScanEvidence)


def req(host="stats.g.doubleclick.net", cat="advertising", third=True):
    return RequestEvidence(url=f"https://{host}/x", host=host,
                           registrable_domain=".".join(host.split(".")[-2:]), resource_type="image",
                           third_party=third, tracker_category=cat if third else "")


def run(action, banner=True, acc=True, rej=True, clicked=True, post=()):
    return ConsentRun(action=action, banner_found=banner, accept_first_layer=acc, reject_first_layer=rej,
                      accept_label="Accept all" if acc else "", reject_label="Reject all" if rej else "",
                      clicked=clicked, pre_click_requests=[], post_click_requests=list(post), cookies=[])


def form(checked=False, with_box=True):
    fields = [FormField(name="email", type="email")]
    if with_box:
        fields.append(FormField(name="consent", type="checkbox", checked=checked, label="I agree to marketing"))
    return FormEvidence(action="/signup", method="post", fields=fields, has_checkbox=with_box)


def make_ev(requests=(), runs=(), forms=(), links=(), signals=None, final_url="https://shop.example.test/"):
    return ScanEvidence(scan_id="t1", target_url=final_url, final_url=final_url, title="t",
                        collected_at=datetime.now(timezone.utc), requests=list(requests), cookies=[],
                        forms=list(forms), links=list(links), consent_runs=list(runs),
                        signals=signals or PageSignals(https=True))