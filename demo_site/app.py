from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI()

TRACK = ["https://www.google-analytics.com/g/collect?v=2&demo=1",
         "https://stats.g.doubleclick.net/g/collect?v=2&demo=1"]

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Glow Demo Store</title></head>
<body><h1>Glow Demo Store</h1>
<form action="/signup" method="post">
<input name="email" type="email" required autocomplete="email">
<input name="phone" type="tel">
__CHECKBOX__
<button type="submit">Subscribe</button></form>
__BANNER__
<footer><a href="/privacy">Privacy Policy</a> | <a href="/contact">Contact</a>__GRIEVANCE__</footer>
<script>
const T = __TRACKS__;
const fire = () => T.forEach(u => { new Image().src = u; });
__PRE__
const b = document.getElementById('cb');
if (b) {
  document.getElementById('acc').onclick = () => { fire(); b.remove(); };
  const r = document.getElementById('rej');
  if (r) r.onclick = () => b.remove();
}
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def home(banner: int = 1, reject: int = 1, pretrack: int = 0,
         consent_box: int = 1, grievance: int = 1):
    rej = ('<button id="rej">Reject all</button>' if reject
           else '<button id="mp">Manage preferences</button>')
    banner_html = (f'<div id="cb" style="position:fixed;bottom:0;left:0;right:0;'
                   f'background:#eee;padding:12px">We use cookies. '
                   f'<button id="acc">Accept all</button> {rej}</div>') if banner else ""
    checkbox = ('<label><input type="checkbox" name="consent"' + (' checked' if consent_box == 2 else '') +
                '> I agree to receive offers and to the processing of my data for marketing</label>') if consent_box else ""
    return (PAGE.replace("__CHECKBOX__", checkbox)
            .replace("__BANNER__", banner_html)
            .replace("__GRIEVANCE__", ' | <a href="/grievance">Grievance Officer</a>' if grievance else "")
            .replace("__TRACKS__", str(TRACK))
            .replace("__PRE__", "fire();" if pretrack else ""))


@app.get("/privacy", response_class=HTMLResponse)
def privacy():
    return ("<html><body><h1>Privacy Policy</h1>"
            "<p>We collect your email address and phone number when you subscribe. "
            "We use this information to send you offers and to improve our services. "
            "We may share data with our advertising and analytics partners. "
            "We keep your information for as long as necessary.</p></body></html>")


@app.get("/contact", response_class=HTMLResponse)
def contact():
    return "<html><body><h1>Contact</h1><p>hello@example.test</p></body></html>"


@app.get("/grievance", response_class=HTMLResponse)
def grievance_page():
    return "<html><body><h1>Grievance Officer</h1><p>grievance@example.test</p></body></html>"


@app.post("/signup", response_class=HTMLResponse)
def signup():
    return "<html><body>Thanks</body></html>"