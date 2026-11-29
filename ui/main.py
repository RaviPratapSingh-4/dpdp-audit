"""Streamlit UI for dpdp-audit. Run from the repo root: python -m streamlit run ui/main.py"""
import streamlit as st
from dotenv import load_dotenv

from app.export import STATUS_TITLES, to_html, to_json, to_markdown
from app.findings import Report
from ui.client import TERMINAL, ApiClient, ApiError

load_dotenv()
st.set_page_config(page_title="dpdp-audit", layout="wide")

TRI = {"Unknown": None, "Yes": True, "No": False}


@st.cache_resource
def client() -> ApiClient:
    return ApiClient.from_env()


def show_report(detail: dict) -> None:
    rep = Report.model_validate(detail["report"])
    st.caption(rep.disclaimer)
    cols = st.columns(len(STATUS_TITLES))
    for col, (status, title) in zip(cols, STATUS_TITLES.items()):
        col.metric(title, sum(f.status == status for f in rep.findings))
    for status, title in STATUS_TITLES.items():
        items = [f for f in rep.findings if f.status == status]
        if not items:
            continue
        st.subheader(title)
        for f in items:
            with st.expander(f"{f.title} ({f.requirement_id}) - {f.severity.value}"):
                st.write(f.summary)
                st.caption(f"Confidence: {f.confidence.value}")
                for e in f.evidence:
                    st.code(f"{e.kind}: {e.ref}" + (f" ({e.detail})" if e.detail else ""), language=None)
                if f.legal_refs:
                    st.write("Legal references: " + "; ".join(f.legal_refs))
                if f.recommendation:
                    st.write("Recommendation: " + f.recommendation)
                if f.limitations:
                    st.caption("Limitations: " + f.limitations)
    if rep.not_evaluated:
        st.subheader("Not evaluated in this scan")
        for x in rep.not_evaluated:
            st.write("- " + x)
    c1, c2, c3 = st.columns(3)
    name = f"dpdp-report-{detail['id'][:8]}"
    c1.download_button("Download Markdown", to_markdown(detail["report"]), f"{name}.md", "text/markdown")
    c2.download_button("Download HTML", to_html(detail["report"]), f"{name}.html", "text/html")
    c3.download_button("Download JSON", to_json(detail["report"]), f"{name}.json", "application/json")


@st.fragment(run_every=3)
def scan_view(scan_id: str) -> None:
    try:
        detail = client().get_scan(scan_id)
    except ApiError as e:
        st.error(str(e))
        return
    st.write(f"**{detail['target_url']}** - status: `{detail['status']}`")
    if detail["status"] not in TERMINAL:
        st.info("Scan in progress; this view refreshes automatically.")
    elif detail["status"] == "failed":
        st.error(detail.get("error") or "scan failed")
    elif detail.get("report"):
        show_report(detail)


def new_scan_form() -> None:
    with st.form("new_scan"):
        url = st.text_input("Target URL", "http://localhost:8001/")
        c1, c2, c3 = st.columns(3)
        basis = c1.selectbox("Consent is the legal basis", list(TRI))
        kids = c2.selectbox("Audience includes children", list(TRI))
        ecom = c3.selectbox("E-commerce with 2 crore+ registered users", list(TRI))
        analyze = st.checkbox("Analyse the privacy policy with the LLM (sends public policy text to Groq/Gemini)")
        fp = st.text_input("First-party domains (optional, comma-separated)")
        go = st.form_submit_button("Start scan")
    if go:
        payload = {"url": url.strip(), "consent_is_basis": TRI[basis], "audience_includes_children": TRI[kids],
                   "ecommerce_ge_2cr_users": TRI[ecom], "analyze_policy": analyze,
                   "first_party": [d.strip() for d in fp.split(",") if d.strip()]}
        try:
            st.session_state["selected"] = client().create_scan(payload)["id"]
            st.success("Scan queued; see the Scans tab.")
        except ApiError as e:
            st.error(str(e))


def scans_tab() -> None:
    try:
        scans = client().list_scans()
    except ApiError as e:
        st.error(str(e))
        return
    if not scans:
        st.write("No scans yet.")
        return
    st.dataframe([{"id": s["id"][:8], "target": s["target_url"], "status": s["status"],
                   "created": s["created_at"], "finished": s["finished_at"]} for s in scans],
                 hide_index=True)
    ids = [s["id"] for s in scans]
    sel = st.session_state.get("selected")
    pick = st.selectbox("Open scan", ids, index=ids.index(sel) if sel in ids else 0,
                        format_func=lambda i: next(f"{i[:8]}  {s['target_url']}  [{s['status']}]" for s in scans if s["id"] == i))
    st.session_state["selected"] = pick
    scan_view(pick)


st.title("dpdp-audit")
st.caption("Evidence-based DPDP readiness signals. Not legal advice, not a compliance certification.")
if not client().health():
    st.error(f"API not reachable at {client().base_url}. Start it first (see PROJECT_STATE.md).")
    st.stop()
tab_new, tab_scans = st.tabs(["New scan", "Scans"])
with tab_new:
    new_scan_form()
with tab_scans:
    scans_tab()
