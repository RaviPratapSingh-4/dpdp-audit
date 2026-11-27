import argparse
import pathlib

from app.collector.collect import collect
from collections import Counter
from app.collector.consent import run_consent_tests


ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--first-party", nargs="*", default=[])
args = ap.parse_args()

ev = collect(args.url, tuple(args.first_party))
ev.consent_runs = run_consent_tests(args.url, tuple(args.first_party))
out = pathlib.Path("data") / f"{ev.scan_id}.json"
out.write_text(ev.model_dump_json(indent=2), encoding="utf-8")
print(out)
print("requests:", len(ev.requests), "third-party:", sum(r.third_party for r in ev.requests))
print("cookies:", len(ev.cookies), "forms:", len(ev.forms))
print("links:", sorted({l.kind for l in ev.links}))
print("policy chars:", len(ev.policy.text) if ev.policy else None)
print("notes:", ev.notes)

for r in ev.consent_runs:
    def cats(rs): return dict(Counter(x.tracker_category for x in rs if x.third_party and x.tracker_category))
    print(f"[{r.action}] banner={r.banner_found} accept_1st={r.accept_first_layer} "
          f"reject_1st={r.reject_first_layer} clicked={r.clicked}")
    print("   pre-click trackers:", cats(r.pre_click_requests))
    print("   post-click trackers:", cats(r.post_click_requests))