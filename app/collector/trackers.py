import functools
import pathlib

import yaml


@functools.lru_cache
def _entries() -> list[tuple[str, str]]:
    path = pathlib.Path(__file__).parent.parent / "data" / "trackers.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [(m, cat) for cat, ms in data.items() for m in ms]


def classify_host(host: str) -> str | None:
    h = host.lower()
    for m, cat in _entries():
        if h == m or h.endswith("." + m):
            return cat
    return None