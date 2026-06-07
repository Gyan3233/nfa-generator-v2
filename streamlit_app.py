"""
NFA Generator — Streamlit App
SAP-themed UI | Dynamic data via free APIs | Ariba-ready architecture
"""
import streamlit as st
import asyncio, os, json
from datetime import datetime
from database.schema import create_tables

create_tables()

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
from services.template_service import load_template

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NFA Generator",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── SAP Design System CSS ─────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Fonts & base ── */
@import url('https://fonts.googleapis.com/css2?family=72:wght@300;400;500;600;700&family=Inter:wght@300;400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: '72', 'Inter', -apple-system, sans-serif !important;
}

/* ── SAP color tokens ── */
:root {
    --sap-blue:       #0A6ED1;
    --sap-blue-dark:  #0854A0;
    --sap-blue-light: #EBF5FB;
    --sap-shell:      #354A5E;
    --sap-green:      #107E3E;
    --sap-green-lt:   #F1FBF0;
    --sap-orange:     #E9730C;
    --sap-red:        #BB0000;
    --sap-grey-1:     #F7F7F7;
    --sap-grey-2:     #EDEDED;
    --sap-grey-3:     #D9D9D9;
    --sap-grey-6:     #6A6D70;
    --sap-text:       #32363A;
    --sap-border:     #D9D9D9;
    --sap-radius:     6px;
    --sap-shadow:     0 2px 8px rgba(0,0,0,.10), 0 0 2px rgba(0,0,0,.06);
}

/* ── Hide default Streamlit chrome ── */
#MainMenu, footer, header {visibility: hidden;}
.block-container {padding-top: 0 !important; max-width: 1280px;}

/* ── SAP Shell Bar ── */
.sap-shell {
    background: var(--sap-shell);
    color: #fff;
    padding: 0 24px;
    height: 44px;
    display: flex;
    align-items: center;
    gap: 12px;
    margin: -1rem -1rem 0 -1rem;
    position: sticky; top: 0; z-index: 999;
    box-shadow: 0 2px 4px rgba(0,0,0,.25);
}
.sap-shell-logo {
    width: 28px; height: 28px;
    background: #fff;
    border-radius: 4px;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
}
.sap-shell-title { font-size: 15px; font-weight: 600; letter-spacing: .01em; }
.sap-shell-sub   { font-size: 12px; opacity: .65; }
.sap-shell-badge {
    margin-left: auto;
    font-size: 11px; font-family: monospace;
    background: rgba(255,255,255,.12);
    border: 1px solid rgba(255,255,255,.22);
    padding: 2px 10px; border-radius: 20px;
}

/* ── Page header ── */
.page-header {
    padding: 20px 0 12px;
    border-bottom: 2px solid var(--sap-blue);
    margin-bottom: 20px;
}
.page-title  { font-size: 22px; font-weight: 600; color: var(--sap-blue-dark); margin: 0; }
.page-sub    { font-size: 13px; color: var(--sap-grey-6); margin: 2px 0 0; }

/* ── SAP Panel / Card ── */
.sap-panel {
    background: #fff;
    border: 1px solid var(--sap-border);
    border-radius: var(--sap-radius);
    box-shadow: var(--sap-shadow);
    margin-bottom: 16px;
    overflow: hidden;
}
.sap-panel-header {
    background: var(--sap-grey-1);
    border-bottom: 1px solid var(--sap-border);
    padding: 10px 16px;
    display: flex; align-items: center; gap: 10px;
    font-size: 13px; font-weight: 600; color: var(--sap-text);
}
.sap-panel-body { padding: 16px; }

/* ── Section headers inside NFA ── */
.nfa-section-title {
    font-size: 13px; font-weight: 600;
    color: var(--sap-blue-dark);
    padding: 8px 0 6px;
    border-bottom: 2px solid var(--sap-blue-light);
    margin: 18px 0 10px;
    display: flex; align-items: center; gap: 8px;
}
.nfa-step-badge {
    background: var(--sap-blue);
    color: #fff; font-size: 11px; font-weight: 700;
    width: 22px; height: 22px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center;
    flex-shrink: 0;
}

/* ── KPI tiles ── */
.kpi-row { display: flex; gap: 12px; margin: 8px 0; }
.kpi-tile {
    flex: 1;
    background: var(--sap-blue-light);
    border: 1px solid #BDD9F2;
    border-radius: var(--sap-radius);
    padding: 14px 12px;
    text-align: center;
}
.kpi-val { font-size: 28px; font-weight: 700; color: var(--sap-blue-dark); line-height: 1; }
.kpi-lbl { font-size: 11px; color: var(--sap-grey-6); margin-top: 4px; text-transform: uppercase; letter-spacing: .04em; }

/* ── Recommendation box ── */
.rec-box {
    background: var(--sap-green-lt);
    border: 1px solid #A9D9B0;
    border-left: 4px solid var(--sap-green);
    border-radius: var(--sap-radius);
    padding: 14px 16px; margin: 8px 0;
}
.rec-name { font-size: 15px; font-weight: 600; color: var(--sap-green); margin-bottom: 4px; }

/* ── Award value banner ── */
.award-banner {
    background: linear-gradient(135deg, var(--sap-blue-dark) 0%, var(--sap-blue) 100%);
    color: #fff; border-radius: var(--sap-radius);
    padding: 18px 20px; margin: 8px 0;
    display: flex; align-items: center; justify-content: space-between;
}
.award-amount { font-size: 26px; font-weight: 700; font-family: monospace; }
.award-detail { font-size: 12px; opacity: .8; margin-top: 2px; }

/* ── Approval box ── */
.approval-box {
    background: #FEF9EC;
    border: 1px solid #F0C84B;
    border-left: 4px solid var(--sap-orange);
    border-radius: var(--sap-radius);
    padding: 12px 16px; margin: 8px 0;
    font-weight: 500; font-size: 13px;
}

/* ── Data source badge ── */
.ds-badge {
    display: inline-flex; align-items: center; gap: 5px;
    font-size: 11px; padding: 3px 10px;
    border-radius: 20px; font-family: monospace;
    font-weight: 600; letter-spacing: .03em;
}
.ds-demo  { background: #E8F4FD; color: #0A6ED1; border: 1px solid #BDD9F2; }
.ds-ariba { background: #FFF3E0; color: #E65100; border: 1px solid #FFCC80; }
.ds-mock  { background: #F3E5F5; color: #6A1B9A; border: 1px solid #CE93D8; }

/* ── Step progress bar ── */
.steps-bar { display: flex; gap: 0; margin-bottom: 16px; }
.step-item {
    flex: 1; text-align: center; padding: 8px 4px;
    font-size: 11px; color: var(--sap-grey-6);
    border-bottom: 2px solid var(--sap-border);
    transition: all .2s;
}
.step-item.active { color: var(--sap-blue); border-color: var(--sap-blue); font-weight: 600; }
.step-item.done   { color: var(--sap-green); border-color: var(--sap-green); }
.step-num { font-size: 15px; display: block; margin-bottom: 2px; }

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
}
[data-testid="stSidebar"] .stButton > button:hover {
    border-color: var(--sap-blue) !important;
    color: var(--sap-blue) !important;
    background: var(--sap-blue-light) !important;
}

/* ── Primary button ── */
.stButton > button[kind="primary"] {
    background: var(--sap-blue) !important;
    border: none !important;
    border-radius: var(--sap-radius) !important;
    font-weight: 600 !important;
    letter-spacing: .02em !important;
}
.stButton > button[kind="primary"]:hover {
    background: var(--sap-blue-dark) !important;
}

/* ── Input fields ── */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    border-radius: var(--sap-radius) !important;
    border-color: var(--sap-border) !important;
    font-family: inherit !important;
}
.stTextInput > div > div > input:focus {
    border-color: var(--sap-blue) !important;
    box-shadow: 0 0 0 2px rgba(10,110,209,.15) !important;
}

/* ── Dataframe ── */
[data-testid="stDataFrame"] {
    border: 1px solid var(--sap-border);
    border-radius: var(--sap-radius);
    overflow: hidden;
}

/* ── Info / warning boxes ── */
.stAlert { border-radius: var(--sap-radius) !important; }

/* ── Live rate chip ── */
.rate-chip {
    display: inline-flex; align-items: center; gap: 4px;
    background: var(--sap-green-lt); color: var(--sap-green);
    border: 1px solid #A9D9B0; border-radius: 20px;
    font-size: 11px; padding: 2px 10px; font-family: monospace;
}
</style>
""", unsafe_allow_html=True)


# ── SAP Shell Bar ─────────────────────────────────────────────────────────────
SAP_LOGO_SVG = """
<svg width="20" height="20" viewBox="0 0 40 40" fill="none">
  <rect width="40" height="40" rx="4" fill="#0A6ED1"/>
  <path d="M8 28V12h6c3.3 0 5 1.5 5 4.5 0 1.8-.7 3.1-2.2 3.9L21 28h-4.5l-3.5-7H12v7H8z" fill="white"/>
  <path d="M12 18h1.8c1.4 0 2.2-.6 2.2-1.8S15.2 15 13.8 15H12v3z" fill="#0A6ED1"/>
  <path d="M22 28l5-16h4l5 16h-3.8l-.9-3h-4.6l-.9 3H22zm5.5-6h3l-1.5-5.5L27.5 22z" fill="white"/>
</svg>"""

data_source = os.environ.get("DATA_SOURCE", "demo")
badge_map   = {"demo":"⚡ DEMO MODE","ariba":"🔗 ARIBA LIVE","mock":"🧪 MOCK MODE"}
badge_label = badge_map.get(data_source, "⚡ DEMO MODE")

st.markdown(f"""
<div class="sap-shell">
  <div class="sap-shell-logo">{SAP_LOGO_SVG}</div>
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
                  display:inline-flex;align-items:center;justify-content:center;margin-bottom:8px;">
        {SAP_LOGO_SVG.replace('width="20" height="20"','width="32" height="32"')}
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

    selected_template = st.selectbox(
        "Client Template",
        [
            "client_a",
            "client_b",
            "client_c"
        ],
        help="Select client-specific NFA format"
    )
    try:

        preview_template = load_template(
            selected_template
        )

        st.info(
            f"""
        Industry: {preview_template['industry']}
        Currency: {preview_template['currency']}
        """
        )

        st.success(
            "Approval Flow: "
            + " → ".join(
                preview_template["approval_flow"]
            )
        )

    except Exception:
        pass
    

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
            # st.session_state["step"] = 2
            # st.write("🤖 AI generating NFA content...")
            # prog.progress(55)
            # try:
            #     gen = NFAGeneratorService()
            #     nfa = run_async(gen.generate(event_data, notes or None))
            #     st.write("✅ NFA content generated")
            # except Exception as e:
            #     st.error(f"Generation failed: {e}")
            #     st.stop()
            st.session_state["step"] = 2
            st.write("🤖 AI generating NFA content...")
            prog.progress(55)
            try:
                template = load_template(
                    selected_template
                )

                gen = NFAGeneratorService()

                nfa = run_async(
                    gen.generate(
                        event_data,
                        template,
                        notes or None
                    )
                )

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
        st.session_state["template"] = template
        st.session_state["step"]      = 3
        st.rerun()

    # ── NFA Document Preview ──────────────────────────────────────────────────
    if "nfa" in st.session_state:
        nfa        = st.session_state["nfa"]
        event_data = st.session_state.get("event_data", {})
        fp         = st.session_state.get("filepath","")

        template = st.session_state.get(
            "template",
            {}
        )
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
            if st.button(
                "✅ Submit for Approval",
                use_container_width=True
            ):

                st.session_state[
                    "approval_status"
                ] = "SUBMITTED"

                st.success(
                    "NFA submitted successfully."
                )

            if "approval_status" in st.session_state:

                st.info(
                    f"Workflow Status: "
                    f"{st.session_state['approval_status']}"
                )    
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
        <div style="text-align:center;margin-bottom:4px;">
          <div style="font-size:20px;font-weight:700;color:#0854A0;letter-spacing:.02em;">
            NOTE FOR APPROVAL (NFA)
          </div>
          <div style="font-size:13px;font-weight:600;color:#32363A;margin:2px 0;">
            {nfa.get('nfa_title','')}
          </div>
          <div style="font-size:11px;color:#0A6ED1;">
              {template.get('template','')}
              |  
              {template.get('client_name','')}
              |
              {template.get('industry','')}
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
        for col, val, lbl in [(c1,sp.get("invited","—"),"Invited"),
                               (c2,sp.get("participated","—"),"Participated"),
                               (c3,sp.get("non_responsive","—"),"Non-Responsive")]:
            with col:
                st.markdown(f'<div class="kpi-tile"><div class="kpi-val">{val}</div><div class="kpi-lbl">{lbl}</div></div>', unsafe_allow_html=True)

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
        <div class="rec-box">
          <div class="rec-name">🏆 {rec.get('recommended_supplier','—')}</div>
          <div style="font-size:13px;color:#32363A;">{rec.get('reason','—')}</div>
        </div>
        """, unsafe_allow_html=True)

        # 6. Total Award Value
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">6</span> Total Award Value</div>', unsafe_allow_html=True)
        av = nfa.get("total_award_value",{})
        st.markdown(f"""
        <div class="award-banner">
          <div>
            <div class="award-amount">
              {av.get('currency','INR')} {av.get('amount',0):,.0f}
            </div>
            <div class="award-detail">{av.get('quantity')} {av.get('unit')}</div>
          </div>
          <div style="opacity:.4;font-size:36px;">₹</div>
        </div>
        """, unsafe_allow_html=True)

        # 7. Justification
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">7</span> Justification</div>', unsafe_allow_html=True)
        st.write(nfa.get("justification","—"))

        # 8. Approval Request
        st.markdown('<div class="nfa-section-title"><span class="nfa-step-badge">8</span> Approval Request</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="approval-box">⚠️ {nfa.get("approval_request","—")}</div>', unsafe_allow_html=True)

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
        <div style="text-align:center;padding:80px 20px;color:#6A6D70;
                    border:2px dashed #D9D9D9;border-radius:8px;background:#FAFAFA;">
          <div style="font-size:56px;margin-bottom:12px;">📋</div>
          <div style="font-size:16px;font-weight:600;color:#32363A;margin-bottom:6px;">
            No NFA Generated Yet
          </div>
          <div style="font-size:13px;">
            Enter a Sourcing Event ID in the panel on the left and click
            <b>Generate NFA</b>
          </div>
          <div style="margin-top:20px;font-size:12px;color:#9E9E9E;">
            💡 Try Event ID: <code>DOC54291028</code>
          </div>
        </div>
        """, unsafe_allow_html=True)
