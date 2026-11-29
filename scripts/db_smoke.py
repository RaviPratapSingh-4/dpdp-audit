import argparse
import pathlib

from app.db import Store, make_engine
from app.models import ScanEvidence
from app.rules.engine import evaluate

ap = argparse.ArgumentParser()
ap.add_argument("scan_json")
a = ap.parse_args()

ev = ScanEvidence.model_validate_json(pathlib.Path(a.scan_json).read_text(encoding="utf-8"))
rep = evaluate(ev)
store = Store(make_engine())
store.check_schema()
sid = store.create_scan(ev.target_url, rep.context.model_dump(mode="json"))
store.mark_running(sid)
store.save_result(sid, ev.model_dump(mode="json"), rep.model_dump(mode="json"))
rec = store.get(sid)
print(f"stored {sid}: status={rec.status}, findings={len(rec.report['findings'])}, listed={len(store.list())}")