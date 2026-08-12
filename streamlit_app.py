"""
NFA Generator — Streamlit App
SAP-themed UI | Dynamic data via free APIs | Ariba-ready architecture
"""
import streamlit as st
import asyncio, os, json
from datetime import datetime

# ── Secrets → env vars (must be before any service import) ───────────────────
for k in ["GROQ_API_KEY","LLM_PROVIDER","DATA_SOURCE","OPENAI_API_KEY"]:
    if k in st.secrets:
        os.environ[k] = st.secrets[k]

os.environ.setdefault("LLM_PROVIDER",  "groq")
os.environ.setdefault("DATA_SOURCE",   "demo")   # demo | ariba | mock
os.environ.setdefault("OUTPUT_DIR",    "/tmp/nfa_outputs")

from services.data_source    import DataSourceService
from services.nfa_generator  import NFAGeneratorService
from services.document_service import DocumentService

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NFA Generator",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── SAP Horizon-inspired Design System CSS ────────────────────────────────────
st.markdown("""
<style>
/* ── Fonts & base ── */
@import url('https://fonts.googleapis.com/css2?family=72:wght@300;400;500;600;700&family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', '72', -apple-system, sans-serif !important;
}

/* ── Design tokens ── */
:root {
    --sap-blue:        #0A6ED1;
    --sap-blue-dark:   #073E7A;
    --sap-blue-mid:    #0854A0;
    --sap-blue-light:  #EEF6FD;
    --sap-teal:        #1F8FA6;
    --sap-shell:       #1A2B3C;
    --sap-shell-2:     #24405A;
    --sap-green:       #0E7A3D;
    --sap-green-lt:    #EFFAF2;
    --sap-orange:      #DD6B0F;
    --sap-red:          #C4314B;
    --sap-grey-0:      #FBFBFC;
    --sap-grey-1:      #F5F6F8;
    --sap-grey-2:      #ECEEF1;
    --sap-grey-3:      #DDE1E6;
    --sap-grey-6:      #6D7580;
    --sap-text:        #1D2129;
    --sap-border:      #E1E4E9;
    --sap-radius:      10px;
    --sap-radius-lg:   14px;
    --sap-shadow-sm:   0 1px 2px rgba(16,24,40,.06);
    --sap-shadow:      0 1px 3px rgba(16,24,40,.06), 0 6px 20px -4px rgba(16,24,40,.10);
    --sap-shadow-lg:   0 4px 12px rgba(16,24,40,.08), 0 16px 40px -8px rgba(16,24,40,.16);
    --ease: cubic-bezier(.4,0,.2,1);
}

* { scroll-behavior: smooth; }

/* ── Page canvas ── */
[data-testid="stAppViewContainer"] {
    background:
        radial-gradient(1200px 600px at 100% -10%, rgba(10,110,209,.05), transparent),
        var(--sap-grey-0);
}

/* ── Hide default Streamlit chrome ── */
#MainMenu, footer, header {visibility: hidden;}
/* Keep the sidebar re-open control visible — it lives inside <header>, which we hide above */
[data-testid="collapsedControl"] {
    visibility: visible !important;
    display: flex !important;
    position: fixed; top: 10px; left: 10px; z-index: 1000;
}
.block-container {padding-top: 0 !important; max-width: 1280px;}

/* ── Shell Bar (glass) ── */
.sap-shell {
    background: linear-gradient(100deg, var(--sap-shell) 0%, var(--sap-shell-2) 100%);
    color: #fff;
    padding: 0 24px;
    height: 50px;
    display: flex;
    align-items: center;
    gap: 12px;
    margin: -1rem -1rem 0 -1rem;
    position: sticky; top: 0; z-index: 999;
    box-shadow: 0 4px 24px rgba(10,20,35,.25);
    border-bottom: 1px solid rgba(255,255,255,.06);
}
.sap-shell::after {
    content: ""; position: absolute; left: 0; right: 0; bottom: -2px; height: 2px;
    background: linear-gradient(270deg, var(--sap-blue), var(--sap-teal), var(--sap-blue-dark), var(--sap-blue));
    background-size: 300% 300%;
    animation: shell-gradient-flow 8s ease infinite;
    opacity: .9;
}
@keyframes shell-gradient-flow {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
.sap-shell-logo {
    width: 30px; height: 30px;
    background: #fff;
    border-radius: 7px;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 2px 6px rgba(0,0,0,.2);
}
.sap-shell-title { font-size: 15px; font-weight: 700; letter-spacing: .01em; }
.sap-shell-sub   { font-size: 11.5px; opacity: .6; font-weight: 400; }
.sap-shell-badge {
    margin-left: auto;
    font-size: 10.5px; font-family: 'JetBrains Mono', monospace; letter-spacing: .03em;
    background: rgba(255,255,255,.10);
    border: 1px solid rgba(255,255,255,.18);
    padding: 4px 12px; border-radius: 20px;
    backdrop-filter: blur(6px);
}

/* ── Page header ── */
.page-header {
    padding: 26px 0 16px;
    margin-bottom: 22px;
    position: relative;
}
.page-header::after {
    content: ""; position: absolute; left: 0; bottom: 0; width: 64px; height: 3px;
    background: linear-gradient(90deg, var(--sap-blue), var(--sap-teal));
    border-radius: 3px;
}
.page-title  { font-size: 24px; font-weight: 800; color: var(--sap-text); margin: 0; letter-spacing: -.01em; }
.page-sub    { font-size: 13.5px; color: var(--sap-grey-6); margin: 4px 0 0; }

/* ── Panel / Card ── */
.sap-panel {
    background: #fff;
    border: 1px solid var(--sap-border);
    border-radius: var(--sap-radius-lg);
    box-shadow: var(--sap-shadow);
    margin-bottom: 16px;
    overflow: hidden;
    transition: box-shadow .25s var(--ease), transform .25s var(--ease);
}
.sap-panel:hover { box-shadow: var(--sap-shadow-lg); }
.sap-panel-header {
    background: linear-gradient(180deg, var(--sap-grey-0), var(--sap-grey-1));
    border-bottom: 1px solid var(--sap-border);
    padding: 12px 18px;
    display: flex; align-items: center; gap: 10px;
    font-size: 12.5px; font-weight: 700; color: var(--sap-text);
    text-transform: uppercase; letter-spacing: .04em;
}
.sap-panel-body { padding: 18px; }

/* ── Section headers inside NFA ── */
.nfa-section-title {
    font-size: 13.5px; font-weight: 700;
    color: var(--sap-blue-dark);
    padding: 10px 0 8px;
    border-bottom: 2px solid var(--sap-blue-light);
    margin: 22px 0 12px;
    display: flex; align-items: center; gap: 10px;
    letter-spacing: .01em;
}
.nfa-step-badge {
    background: linear-gradient(135deg, var(--sap-blue), var(--sap-blue-mid));
    color: #fff; font-size: 11px; font-weight: 700;
    width: 24px; height: 24px; border-radius: 7px;
    display: inline-flex; align-items: center; justify-content: center;
    flex-shrink: 0;
    box-shadow: 0 2px 6px rgba(10,110,209,.35);
}

/* ── KPI tiles ── */
.kpi-row { display: flex; gap: 12px; margin: 10px 0; }
.kpi-tile {
    flex: 1;
    background: linear-gradient(160deg, var(--sap-blue-light), #fff);
    border: 1px solid #D5E8FA;
    border-radius: var(--sap-radius);
    padding: 16px 12px;
    text-align: center;
    transition: transform .2s var(--ease), box-shadow .2s var(--ease);
}
.kpi-tile:hover {
    transform: translateY(-4px);
    box-shadow: 0 0 0 1px rgba(10,110,209,.15), 0 12px 28px -8px rgba(10,110,209,.45);
    border-color: var(--sap-blue);
}
.kpi-val { font-size: 30px; font-weight: 800; color: var(--sap-blue-dark); line-height: 1; letter-spacing: -.02em; }
.kpi-lbl { font-size: 10.5px; color: var(--sap-grey-6); margin-top: 6px; text-transform: uppercase; letter-spacing: .06em; font-weight: 600; }

/* ── Recommendation box ── */
.rec-box {
    background: linear-gradient(135deg, var(--sap-green-lt), #fff);
    border: 1px solid #C4E9CD;
    border-left: 4px solid var(--sap-green);
    border-radius: var(--sap-radius);
    padding: 16px 18px; margin: 8px 0;
    box-shadow: var(--sap-shadow-sm);
}
.rec-name { font-size: 16px; font-weight: 700; color: var(--sap-green); margin-bottom: 4px; letter-spacing: -.01em; }

/* ── Award value banner (glassmorphism) ── */
.award-banner-bg {
    background: linear-gradient(135deg, var(--sap-blue-dark) 0%, var(--sap-blue) 60%, var(--sap-teal) 130%);
    border-radius: var(--sap-radius-lg);
    padding: 22px; margin: 8px 0;
    position: relative; overflow: hidden;
    box-shadow: 0 8px 24px -6px rgba(8,84,160,.45);
}
.award-banner-bg::before, .award-banner-bg::after {
    content: ""; position: absolute; border-radius: 50%;
    background: rgba(255,255,255,.14);
}
.award-banner-bg::before { width: 160px; height: 160px; top: -50px; left: -30px; }
.award-banner-bg::after  { width: 110px; height: 110px; bottom: -35px; right: 10px; }
.award-banner {
    position: relative; z-index: 1;
    background: rgba(255,255,255,.14);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255,255,255,.28);
    border-radius: 12px;
    color: #fff; padding: 18px 20px;
    display: flex; align-items: center; justify-content: space-between;
}
.award-amount { font-size: 28px; font-weight: 800; font-family: 'JetBrains Mono', monospace; letter-spacing: -.01em; }
.award-detail { font-size: 12px; opacity: .85; margin-top: 3px; }

/* ── Approval box ── */
.approval-box {
    background: linear-gradient(135deg, #FEF8E9, #fff);
    border: 1px solid #F2D48A;
    border-left: 4px solid var(--sap-orange);
    border-radius: var(--sap-radius);
    padding: 13px 18px; margin: 8px 0;
    font-weight: 500; font-size: 13px;
    box-shadow: var(--sap-shadow-sm);
}

/* ── Data source badge ── */
.ds-badge {
    display: inline-flex; align-items: center; gap: 5px;
    font-size: 10.5px; padding: 4px 12px;
    border-radius: 20px; font-family: 'JetBrains Mono', monospace;
    font-weight: 600; letter-spacing: .03em;
}
.ds-demo  { background: #E8F4FD; color: #0A6ED1; border: 1px solid #BDD9F2; }
.ds-ariba { background: #FFF3E0; color: #E65100; border: 1px solid #FFCC80; }
.ds-mock  { background: #F3E5F5; color: #6A1B9A; border: 1px solid #CE93D8; }

/* ── Step progress bar (connected stepper) ── */
.steps-bar { display: flex; align-items: flex-start; margin: 4px 0 22px; }
.step-item {
    flex: 1; text-align: center; position: relative;
    font-size: 11px; color: var(--sap-grey-6); font-weight: 500;
    padding-top: 6px;
}
.step-item::before {
    content: ""; position: absolute; top: 15px; left: -50%; width: 100%; height: 2px;
    background: var(--sap-grey-3); z-index: 0;
}
.step-item:first-child::before { display: none; }
.step-num {
    width: 30px; height: 30px; border-radius: 50%;
    background: #fff; border: 2px solid var(--sap-grey-3);
    display: flex; align-items: center; justify-content: center;
    margin: 0 auto 6px; font-size: 13px; font-weight: 700; color: var(--sap-grey-6);
    position: relative; z-index: 1; transition: all .3s var(--ease);
}
.step-item.active .step-num {
    border-color: var(--sap-blue); color: var(--sap-blue);
    box-shadow: 0 0 0 4px rgba(10,110,209,.12);
    background: #fff;
}
.step-item.active { color: var(--sap-blue); font-weight: 700; }
.step-item.done .step-num { border-color: var(--sap-green); background: var(--sap-green); color: #fff; }
.step-item.done { color: var(--sap-green); font-weight: 600; }
.step-item.done::before { background: var(--sap-green); }

/* ── Sidebar tweaks ── */
[data-testid="stSidebar"] {
    background: var(--sap-grey-1) !important;
    border-right: 1px solid var(--sap-border);
}
[data-testid="stSidebar"] .stButton > button {
    background: #fff !important;
    border: 1px solid var(--sap-border) !important;
    color: var(--sap-text) !important;
    border-radius: var(--sap-radius) !important;
    font-size: 12px !important;
    text-align: left !important;
    transition: all .2s var(--ease) !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
    border-color: var(--sap-blue) !important;
    color: var(--sap-blue) !important;
    background: var(--sap-blue-light) !important;
    transform: translateX(2px);
}

/* ── Primary button (pulsing glow) ── */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, var(--sap-blue), var(--sap-blue-mid)) !important;
    border: none !important;
    border-radius: var(--sap-radius) !important;
    font-weight: 700 !important;
    letter-spacing: .02em !important;
    transition: all .2s var(--ease) !important;
    animation: btn-pulse-glow 2.4s ease-in-out infinite;
}
.stButton > button[kind="primary"]:hover {
    box-shadow: 0 6px 20px rgba(10,110,209,.55) !important;
    transform: translateY(-1px);
    animation-play-state: paused;
}
@keyframes btn-pulse-glow {
    0%   { box-shadow: 0 4px 14px rgba(10,110,209,.35), 0 0 0 0 rgba(10,110,209,.45); }
    50%  { box-shadow: 0 4px 20px rgba(10,110,209,.55), 0 0 0 9px rgba(10,110,209,0); }
    100% { box-shadow: 0 4px 14px rgba(10,110,209,.35), 0 0 0 0 rgba(10,110,209,0); }
}

/* ── Input fields ── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    border-radius: var(--sap-radius) !important;
    border-color: var(--sap-border) !important;
    font-family: inherit !important;
    transition: border-color .2s var(--ease), box-shadow .2s var(--ease) !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: var(--sap-blue) !important;
    box-shadow: 0 0 0 3px rgba(10,110,209,.12) !important;
}

/* ── Dataframe ── */
[data-testid="stDataFrame"] {
    border: 1px solid var(--sap-border);
    border-radius: var(--sap-radius);
    overflow: hidden;
    box-shadow: var(--sap-shadow-sm);
}

/* ── Info / warning boxes ── */
.stAlert { border-radius: var(--sap-radius) !important; }

/* ── Progress bar (shimmer) ── */
[data-testid="stProgress"] > div > div {
    border-radius: 20px !important;
    background: var(--sap-grey-2) !important;
    overflow: hidden;
}
[data-testid="stProgress"] > div > div > div {
    background: linear-gradient(90deg, var(--sap-blue), var(--sap-teal)) !important;
    border-radius: 20px !important;
    position: relative;
    overflow: hidden;
}
[data-testid="stProgress"] > div > div > div::after {
    content: ""; position: absolute; top: 0; left: -60%; width: 60%; height: 100%;
    background: linear-gradient(90deg, transparent, rgba(255,255,255,.65), transparent);
    animation: progress-shimmer 1.6s linear infinite;
}
@keyframes progress-shimmer {
    0%   { left: -60%; }
    100% { left: 120%; }
}

/* ── Live rate chip ── */
.rate-chip {
    display: inline-flex; align-items: center; gap: 4px;
    background: var(--sap-green-lt); color: var(--sap-green);
    border: 1px solid #A9D9B0; border-radius: 20px;
    font-size: 11px; padding: 2px 10px; font-family: 'JetBrains Mono', monospace;
}

/* ── Fade-in for generated content ── */
@keyframes fadeUp { from { opacity:0; transform: translateY(10px);} to {opacity:1; transform:none;} }
.fade-in-up {
    opacity: 0;
    animation: fadeUp .55s cubic-bezier(.4,0,.2,1) forwards;
}
.fade-in-up.d1 { animation-delay: .05s; }
.fade-in-up.d2 { animation-delay: .12s; }
.fade-in-up.d3 { animation-delay: .19s; }
.fade-in-up.d4 { animation-delay: .26s; }
.fade-in-up.d5 { animation-delay: .33s; }
</style>
""", unsafe_allow_html=True)


# ── SAP Shell Bar ─────────────────────────────────────────────────────────────
# Simple text/emoji mark — avoids inline-SVG rendering issues some browsers/extensions cause
LOGO_MARK = "📄"

data_source = os.environ.get("DATA_SOURCE", "demo")
badge_map   = {"demo":"⚡ DEMO MODE","ariba":"🔗 ARIBA LIVE","mock":"🧪 MOCK MODE"}
badge_label = badge_map.get(data_source, "⚡ DEMO MODE")

st.markdown(f"""
<div class="sap-shell">
  <div class="sap-shell-logo" style="font-size:16px;">{LOGO_MARK}</div>
  <div>
    <div class="sap-shell-title">NFA Generator</div>
    <div class="sap-shell-sub">SAP Ariba Sourcing · Joule-Enabled · GenAI Powered</div>
  </div>
  <span class="sap-shell-badge">{badge_label}</span>
</div>
""", unsafe_allow_html=True)


# ── Async helper ──────────────────────────────────────────────────────────────
def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed(): raise RuntimeError
        return loop.run_until_complete(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    # Logo section
    st.markdown(f"""
    <div style="text-align:center;padding:16px 0 12px;">
      <div style="background:var(--sap-blue);width:56px;height:56px;border-radius:12px;
                  display:inline-flex;align-items:center;justify-content:center;margin-bottom:8px;
                  font-size:26px;box-shadow:0 4px 12px rgba(10,110,209,.35);">
        {LOGO_MARK}
      </div>
      <div style="font-size:16px;font-weight:700;color:#0854A0;">NFA Generator</div>
      <div style="font-size:11px;color:#6A6D70;">SAP Ariba · GenAI Powered</div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()
    st.markdown("**⚙️ Configuration**")

    groq_key = st.text_input(
        "Groq API Key",
        type="password",
        value=os.environ.get("GROQ_API_KEY",""),
        help="Free key at console.groq.com",
        placeholder="gsk_xxxxxxxxxxxx",
    )
    if groq_key:
        os.environ["GROQ_API_KEY"] = groq_key

    output_fmt = st.selectbox(
        "Output Format",
        ["docx","pdf"],
        format_func=lambda x: "📄 Word Document (.docx)" if x=="docx" else "📑 PDF (.pdf)",
    )

    st.divider()

    # Data source info
    ds = os.environ.get("DATA_SOURCE","demo")
    ds_colors = {"demo":"#0A6ED1","ariba":"#E65100","mock":"#6A1B9A"}
    ds_icons  = {"demo":"⚡","ariba":"🔗","mock":"🧪"}
    ds_labels = {
        "demo":  "Live Demo APIs\n(FakeStore + RandomUser + Frankfurter)",
        "ariba": "SAP Ariba Open APIs\n(Production)",
        "mock":  "Offline Mock\n(Testing Only)",
    }
    st.markdown(f"""
    <div style="background:#F7F7F7;border:1px solid #D9D9D9;border-left:3px solid {ds_colors.get(ds,'#0A6ED1')};
                border-radius:6px;padding:10px 12px;font-size:12px;">
      <div style="font-weight:600;color:{ds_colors.get(ds,'#0A6ED1')};">
        {ds_icons.get(ds,'⚡')} Data Source: {ds.upper()}
      </div>
      <div style="color:#6A6D70;margin-top:3px;white-space:pre-line;">{ds_labels.get(ds,'')}</div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()
    st.markdown("**📌 Sample Event IDs**")
    st.caption("Click to load into the form")

    samples = [
        ("DOC54291028", "IT Hardware"),
        ("DOC78432011", "Office Supplies"),
        ("DOC12345678", "Software Licenses"),
        ("DOC99887766", "Facilities Services"),
        ("DOC55443322", "Corporate Apparel"),
    ]
    for eid, label in samples:
        if st.button(f"  {eid} — {label}", use_container_width=True, key=f"btn_{eid}"):
            st.session_state["event_id"] = eid

    st.divider()

    # Ariba migration note
    st.markdown("""
    <div style="background:#FFF3E0;border:1px solid #FFCC80;border-radius:6px;
                padding:10px 12px;font-size:11px;color:#6D4C00;">
      <b>🔧 To connect SAP Ariba:</b><br/>
      Set in Streamlit Secrets:<br/>
      <code>DATA_SOURCE = "ariba"</code><br/>
      <code>ARIBA_API_KEY = "..."</code><br/>
      <code>ARIBA_CLIENT_ID = "..."</code><br/>
      <code>ARIBA_CLIENT_SECRET = "..."</code><br/>
      <code>ARIBA_REALM = "..."</code><br/>
      No code changes needed ✅
    </div>
    """, unsafe_allow_html=True)


# ── Main layout ───────────────────────────────────────────────────────────────
st.markdown('<div class="page-header"><p class="page-title">📋 Note for Approval Generator</p><p class="page-sub">Enter a Sourcing Event ID to auto-generate an AI-powered NFA document</p></div>', unsafe_allow_html=True)

left, right = st.columns([1, 2.2], gap="large")

# ── LEFT: Input panel ─────────────────────────────────────────────────────────
with left:
    st.markdown('<div class="sap-panel"><div class="sap-panel-header">🔍 Sourcing Event Input</div><div class="sap-panel-body">', unsafe_allow_html=True)

    event_id = st.text_input(
        "Sourcing Event ID *",
        value=st.session_state.get("event_id","DOC54291028"),
        placeholder="e.g. DOC54291028",
        help="Enter any Event ID — data is fetched dynamically",
    )

    notes = st.text_area(
        "Additional Notes",
        placeholder="e.g. Urgent Q2 requirement, specific delivery timeline...",
        height=90,
    )

    if not os.environ.get("GROQ_API_KEY",""):
        st.warning("⚠️ Add Groq API key in sidebar for AI generation. Rule-based fallback will be used otherwise.")

    generate = st.button("▶  Generate NFA", type="primary", use_container_width=True)
    st.markdown('</div></div>', unsafe_allow_html=True)

    # How it works
    st.markdown("""
    <div class="sap-panel">
      <div class="sap-panel-header">ℹ️ How It Works</div>
      <div class="sap-panel-body" style="font-size:12px;color:#6A6D70;line-height:1.8;">
        <b style="color:#32363A;">① Fetch</b> — Live data from public APIs<br/>
        <b style="color:#32363A;">② Generate</b> — Groq AI drafts the NFA<br/>
        <b style="color:#32363A;">③ Review</b> — Preview full document<br/>
        <b style="color:#32363A;">④ Download</b> — DOCX or PDF file<br/>
        <br/>
        <span style="color:#107E3E;font-weight:600;">Ariba-Ready:</span> Switch to live SAP Ariba
        data by updating secrets — zero code changes.
      </div>
    </div>
    """, unsafe_allow_html=True)


# ── RIGHT: Output panel ───────────────────────────────────────────────────────
with right:

    # Step progress
    step_state = st.session_state.get("step", 0)
    steps_html = ""
    labels = [("①","Enter ID"),("②","Fetch Data"),("③","AI Generate"),("④","Review & Download")]
    for i,(num,lbl) in enumerate(labels):
        cls = "done" if i < step_state else ("active" if i == step_state else "")
        steps_html += f'<div class="step-item {cls}"><span class="step-num">{num}</span>{lbl}</div>'
    st.markdown(f'<div class="steps-bar">{steps_html}</div>', unsafe_allow_html=True)

    if generate:
        if not event_id.strip():
            st.error("Please enter a Sourcing Event ID")
            st.stop()

        st.session_state["step"] = 1
        prog = st.progress(0)
        stat = st.status("Starting...", expanded=True)

        with stat:
            # Step 1 — Fetch
            st.write("📡 Fetching live event data...")
            prog.progress(20)
            try:
                svc = DataSourceService()
                event_data = run_async(svc.get_event_details(event_id.strip()))
                st.write(f"✅ Event data loaded — {event_data.get('commodity')} ({event_data.get('data_source','demo').upper()})")
            except Exception as e:
                st.error(f"Data fetch failed: {e}")
                st.stop()

            # Step 2 — Generate
            st.session_state["step"] = 2
            st.write("🤖 AI generating NFA content...")
            prog.progress(55)
            try:
                gen = NFAGeneratorService()
                nfa = run_async(gen.generate(event_data, notes or None))
                st.write("✅ NFA content generated")
            except Exception as e:
                st.error(f"Generation failed: {e}")
                st.stop()

            # Step 3 — Document
            st.session_state["step"] = 3
            st.write("📄 Creating document file...")
            prog.progress(85)
            os.makedirs("/tmp/nfa_outputs", exist_ok=True)
            doc_svc  = DocumentService()
            filepath = doc_svc.create_document(nfa, event_id.strip(), output_fmt)

            prog.progress(100)
            stat.update(label="✅ NFA Generated Successfully!", state="complete")

        st.session_state["nfa"]       = nfa
        st.session_state["filepath"]  = filepath
        st.session_state["event_data"]= event_data
        st.session_state["step"]      = 3
        st.rerun()

    # ── NFA Document Preview ──────────────────────────────────────────────────
    if "nfa" in st.session_state:
        nfa        = st.session_state["nfa"]
        event_data = st.session_state.get("event_data", {})
        fp         = st.session_state.get("filepath","")

        # ── Download + submit row ──
        col_dl, col_sub = st.columns([1,1])
        with col_dl:
            if fp and os.path.exists(fp):
                ext  = "docx" if fp.endswith(".docx") else "pdf"
                mime = ("application/vnd.openxmlformats-officedocument"
                        ".wordprocessingml.document" if ext=="docx" else "application/pdf")
                with open(fp,"rb") as f: fb = f.read()
                st.download_button(
                    f"⬇️ Download NFA (.{ext})", fb,
                    file_name=f"NFA_{event_id.strip()}_{datetime.now().strftime('%Y%m%d')}.{ext}",
                    mime=mime, use_container_width=True, type="primary",
                )
        with col_sub:
            if st.button("✅ Submit for Approval", use_container_width=True):
                st.success("NFA submitted for approval workflow!")

        # ── Data source + rate info ──
        ds_badge_cls = {"demo":"ds-demo","ariba":"ds-ariba","mock":"ds-mock"}.get(event_data.get("data_source","demo"),"ds-demo")
        rate_html = ""
        if event_data.get("usd_to_inr_rate"):
            rate_html = f'&nbsp;&nbsp;<span class="rate-chip">💱 Live: 1 USD = ₹{event_data["usd_to_inr_rate"]:.2f}</span>'

        st.markdown(f"""
        <div style="margin:8px 0 4px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="ds-badge {ds_badge_cls}">
            {'⚡' if event_data.get('data_source')=='demo' else '🔗'} 
            Data: {event_data.get('data_source','demo').upper()}
          </span>
          {rate_html}
          <span style="font-size:11px;color:#6A6D70;margin-left:auto;">
            Generated: {datetime.now().strftime('%d %b %Y %H:%M')}
          </span>
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        # ── NFA document content ──
        st.markdown(f"""
        <div class="fade-in-up" style="text-align:center;margin-bottom:4px;">
          <div style="font-size:20px;font-weight:700;color:#0854A0;letter-spacing:.02em;">
            NOTE FOR APPROVAL (NFA)
          </div>
          <div style="font-size:13px;font-weight:600;color:#32363A;margin:2px 0;">
            {nfa.get('nfa_title','')}
          </div>
          <div style="font-size:11px;color:#6A6D70;">
            Event: {nfa.get('event_id')} &nbsp;|&nbsp;
            {datetime.now().strftime('%d %b %Y')} &nbsp;|&nbsp;
            {nfa.get('department','')} &nbsp;|&nbsp;
            {nfa.get('prepared_by','')}
          </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<hr style="border:none;border-top:2px solid #0A6ED1;margin:10px 0 4px;"/>', unsafe_allow_html=True)

        # 1. Background
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">1</span> Background</div>', unsafe_allow_html=True)
        st.write(nfa.get("background","—"))

        # 2. Supplier Participation
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">2</span> Supplier Participation</div>', unsafe_allow_html=True)
        sp = nfa.get("supplier_participation",{})
        c1,c2,c3 = st.columns(3)
        for col, val, lbl, d in [(c1,sp.get("invited","—"),"Invited","d1"),
                               (c2,sp.get("participated","—"),"Participated","d2"),
                               (c3,sp.get("non_responsive","—"),"Non-Responsive","d3")]:
            with col:
                st.markdown(f'<div class="kpi-tile fade-in-up {d}"><div class="kpi-val">{val}</div><div class="kpi-lbl">{lbl}</div></div>', unsafe_allow_html=True)

        # 3. Commercial Summary
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">3</span> Commercial Summary</div>', unsafe_allow_html=True)
        bids = nfa.get("commercial_summary",[])
        if bids:
            import pandas as pd
            rows = []
            for b in bids:
                curr = b.get("currency","INR")
                rows.append({
                    "Rank":      b.get("rank",""),
                    "Supplier":  b.get("supplier_name","") + (" 🏆 L1" if b.get("l1_indicator") else ""),
                    "Unit Price":f"{curr} {b.get('unit_price',0):,.0f}",
                    "Total Value":f"{curr} {b.get('total_value',0):,.0f}",
                    "Tech Score": b.get("technical_score") or "N/A",
                    "Qualified":  "✅" if b.get("technically_qualified") else "❌",
                })
            df = pd.DataFrame(rows)
            st.dataframe(df, use_container_width=True, hide_index=True,
                         column_config={
                             "Rank": st.column_config.NumberColumn(width="small"),
                             "Supplier": st.column_config.TextColumn(width="large"),
                         })

        # 4. Technical Evaluation
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">4</span> Technical Evaluation</div>', unsafe_allow_html=True)
        st.write(nfa.get("technical_evaluation","—"))

        # 5. Recommendation
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">5</span> Recommendation</div>', unsafe_allow_html=True)
        rec = nfa.get("recommendation",{})
        st.markdown(f"""
        <div class="rec-box fade-in-up">
          <div class="rec-name">🏆 {rec.get('recommended_supplier','—')}</div>
          <div style="font-size:13px;color:#32363A;">{rec.get('reason','—')}</div>
        </div>
        """, unsafe_allow_html=True)

        # 6. Total Award Value
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">6</span> Total Award Value</div>', unsafe_allow_html=True)
        av = nfa.get("total_award_value",{})
        st.markdown(f"""
        <div class="award-banner-bg fade-in-up">
          <div class="award-banner">
            <div>
              <div class="award-amount">
                {av.get('currency','INR')} {av.get('amount',0):,.0f}
              </div>
              <div class="award-detail">{av.get('quantity')} {av.get('unit')}</div>
            </div>
            <div style="opacity:.4;font-size:36px;">₹</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        # 7. Justification
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">7</span> Justification</div>', unsafe_allow_html=True)
        st.write(nfa.get("justification","—"))

        # 8. Approval Request
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">8</span> Approval Request</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="approval-box fade-in-up">⚠️ {nfa.get("approval_request","—")}</div>', unsafe_allow_html=True)

        # Signatures
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">✍</span> Signatures</div>', unsafe_allow_html=True)
        s1,s2,s3 = st.columns(3)
        for col, role, name in [
            (s1,"Prepared By", nfa.get("prepared_by","—")),
            (s2,"Reviewed By",""),
            (s3,"Approved By",""),
        ]:
            with col:
                st.markdown(f"""
                <div style="border:1px solid #D9D9D9;border-radius:6px;padding:12px;min-height:80px;background:#FAFAFA;">
                  <div style="font-size:11px;font-weight:600;color:#6A6D70;text-transform:uppercase;
                              letter-spacing:.05em;margin-bottom:8px;">{role}</div>
                  <div style="font-size:13px;color:#32363A;">{name or '&nbsp;'}</div>
                  <div style="font-size:11px;color:#6A6D70;margin-top:16px;border-top:1px solid #D9D9D9;
                              padding-top:6px;">Date: ___________</div>
                </div>
                """, unsafe_allow_html=True)

    else:
        # Empty state
        st.markdown("""
        <div style="text-align:center;padding:70px 20px;color:#6D7580;
                    border:1.5px dashed #DDE1E6;border-radius:14px;
                    background:linear-gradient(160deg,#FBFBFC,#F5F6F8);">
          <div style="width:64px;height:64px;margin:0 auto 16px;border-radius:16px;
                      background:linear-gradient(135deg,#0A6ED1,#0854A0);
                      display:flex;align-items:center;justify-content:center;
                      box-shadow:0 8px 20px -6px rgba(10,110,209,.5);">
            <span style="font-size:28px;">📋</span>
          </div>
          <div style="font-size:17px;font-weight:700;color:#1D2129;margin-bottom:6px;letter-spacing:-.01em;">
            No NFA generated yet
          </div>
          <div style="font-size:13px;max-width:340px;margin:0 auto;line-height:1.6;">
            Enter a Sourcing Event ID in the panel on the left and click
            <b style="color:#0854A0;">Generate NFA</b>
          </div>
          <div style="margin-top:22px;display:inline-flex;align-items:center;gap:6px;
                      font-size:11.5px;color:#6D7580;background:#fff;border:1px solid #E1E4E9;
                      padding:6px 14px;border-radius:20px;">
            💡 Try Event ID: <code style="color:#0A6ED1;font-weight:600;">DOC54291028</code>
          </div>
        </div>
        """, unsafe_allow_html=True)
