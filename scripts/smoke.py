import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

url = sys.argv[1]
host = urlparse(url).hostname
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    reqs = []
    page.on("request", lambda r: reqs.append(urlparse(r.url).hostname))
    page.goto(url, wait_until="networkidle", timeout=30000)
    print(page.title())
    print(sorted({h for h in reqs if h and h != host}))
    print([c["name"] for c in page.context.cookies()])
    b.close()