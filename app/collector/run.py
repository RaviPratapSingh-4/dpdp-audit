import argparse
import pathlib

from app.collector.collect import collect

ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--first-party", nargs="*", default=[])
args = ap.parse_args()

ev = collect(args.url, tuple(args.first_party))
out = pathlib.Path("data") / f"{ev.scan_id}.json"
out.write_text(ev.model_dump_json(indent=2), encoding="utf-8")
print(out)
print("requests:", len(ev.requests), "third-party:", sum(r.third_party for r in ev.requests))
print("cookies:", len(ev.cookies), "forms:", len(ev.forms))
print("links:", sorted({l.kind for l in ev.links}))
print("policy chars:", len(ev.policy.text) if ev.policy else None)
print("notes:", ev.notes)