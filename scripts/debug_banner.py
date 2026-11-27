import re
import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1]
KW = re.compile(r"agree|accept|reject|decline|settings|cookie|manage|preferences|consent|allow|necessary", re.I)
JS = """() => {
  const out = [];
  const walk = (root) => {
    root.querySelectorAll('button,a,[role=button]').forEach(e => {
      const r = e.getBoundingClientRect();
      if (r.width > 0 && r.height > 0)
        out.push((e.innerText || e.getAttribute('aria-label') || '').trim().slice(0, 60));
    });
    root.querySelectorAll('*').forEach(e => { if (e.shadowRoot) walk(e.shadowRoot); });
  };
  walk(document);
  return out.filter(Boolean);
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(locale="en-IN", timezone_id="Asia/Kolkata",
                        viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(url, wait_until="load", timeout=45000)
    page.wait_for_timeout(8000)
    for f in page.frames:
        try:
            hits = [t for t in f.evaluate(JS) if KW.search(t)]
        except Exception:
            continue
        if hits:
            print(f.url[:100], "->", hits)
    b.close()