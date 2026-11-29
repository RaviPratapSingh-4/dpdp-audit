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
<footer>__FOOTER__</footer>
<script>
const T = __TRACKS__;
const fire = () => T.forEach(u => { new Image().src = u; });
__PRE__
const b = document.getElementById('cb');
if (b) {
  document.getElementById('acc').onclick = () => { fire(); b.remove(); };
  const r = document.getElementById('rej');
  if (r) r.onclick = () => { __REJ__ b.remove(); };
}
</script></body></html>"""

S = {
    "collect": "We collect your name, email address and phone number when you subscribe to our newsletter.",
    "use": "We use this information to send you offers you have asked for and to improve our services.",
    "share": "We share data with our analytics and advertising partners.",
    "noshare": "We do not share your personal data with any third party.",
    "rights_mail": "You can ask us to access, correct or erase your personal data, or to nominate another person "
                   "to exercise your rights, by writing to privacy@glow.example.test.",
    "rights_plain": "You can ask us to access, correct or erase your personal data, or to nominate another person "
                    "to exercise your rights, through your account settings.",
    "withdraw_mail": "You can withdraw your consent at any time by clicking the unsubscribe link in any email "
                     "or by writing to privacy@glow.example.test.",
    "withdraw_plain": "You can withdraw your consent at any time by clicking the unsubscribe link in any email.",
    "board": "If you are not satisfied with our response, you may complain to the Data Protection Board of India.",
    "grievance30": "Our Grievance Officer can be reached at grievance@glow.example.test. "
                   "We respond to every grievance within 30 days.",
    "grievance120": "Our Grievance Officer can be reached at grievance@glow.example.test. "
                    "We respond to every grievance within 120 days.",
    "complaints": "Complaints about how we handle your data are resolved within 30 days.",
    "dpo": "Our Data Protection Officer, Asha Rao, can be reached at dpo@glow.example.test.",
    "retain": "We keep your data for as long as you are subscribed and delete it within 30 days after you unsubscribe.",
}

POLICIES = {
    0: ["We collect your email address and phone number when you subscribe. We use this information to send you "
        "offers and to improve our services. We may share data with our advertising and analytics partners. "
        "We keep your information for as long as necessary."],
    1: [S[k] for k in ("collect", "use", "share", "rights_mail", "withdraw_mail", "board", "grievance30", "dpo", "retain")],
    2: [S[k] for k in ("collect", "use", "noshare", "rights_mail", "withdraw_mail", "board", "grievance30", "dpo", "retain")],
    3: [S[k] for k in ("collect", "use", "share", "rights_mail", "withdraw_mail", "board", "grievance120", "dpo", "retain")],
    4: [S[k] for k in ("collect", "use", "share", "rights_plain", "withdraw_plain", "board", "complaints", "retain")],
    5: [S[k] for k in ("share", "rights_mail", "withdraw_mail", "board", "grievance30", "dpo", "retain")],
}


@app.get("/", response_class=HTMLResponse)
def home(banner: int = 1, reject: int = 1, pretrack: int = 0, consent_box: int = 1, grievance: int = 1,
         contact: int = 1, policylink: int = 1, policy: int = 0, rejtrack: int = 0):
    rej = ('<button id="rej">Reject all</button>' if reject
           else '<button id="mp">Manage preferences</button>')
    banner_html = (f'<div id="cb" style="position:fixed;bottom:0;left:0;right:0;'
                   f'background:#eee;padding:12px">We use cookies. '
                   f'<button id="acc">Accept all</button> {rej}</div>') if banner else ""
    checkbox = ('<label><input type="checkbox" name="consent"' + (' checked' if consent_box == 2 else '') +
                '> I agree to receive offers and to the processing of my data for marketing</label>') if consent_box else ""
    links = []
    if policylink:
        links.append(f'<a href="/privacy?policy={policy}">Privacy Policy</a>')
    if contact:
        links.append('<a href="/contact">Contact</a>')
    if grievance:
        links.append('<a href="/grievance">Grievance Officer</a>')
    return (PAGE.replace("__CHECKBOX__", checkbox)
            .replace("__BANNER__", banner_html)
            .replace("__FOOTER__", " | ".join(links))
            .replace("__TRACKS__", str(TRACK))
            .replace("__PRE__", "fire();" if pretrack else "")
            .replace("__REJ__", "fire();" if rejtrack else ""))


@app.get("/privacy", response_class=HTMLResponse)
def privacy(policy: int = 0):
    paras = POLICIES.get(policy, POLICIES[0])
    return "<html><body><h1>Privacy Policy</h1>" + "".join(f"<p>{p}</p>" for p in paras) + "</body></html>"


@app.get("/contact", response_class=HTMLResponse)
def contact_page():
    return "<html><body><h1>Contact</h1><p>hello@example.test</p></body></html>"


@app.get("/grievance", response_class=HTMLResponse)
def grievance_page():
    return "<html><body><h1>Grievance Officer</h1><p>grievance@example.test</p></body></html>"


@app.post("/signup", response_class=HTMLResponse)
def signup():
    return "<html><body>Thanks</body></html>"