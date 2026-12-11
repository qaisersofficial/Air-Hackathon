"""License Sahulat - Punjab driving licence guide (retrieval only, no LLM)."""
import logging, time, uuid
import streamlit as st
from engine import Engine, load_kb, mask_pii, clean_input

st.set_page_config(page_title="License Sahulat", page_icon=":material/badge:", layout="centered")
logging.basicConfig(filename="chat.log", level=logging.INFO)

ss = st.session_state
ss.setdefault("chats", {})          # chat_id -> {"title": str, "msgs": [...]}
ss.setdefault("current", None)
ss.setdefault("times", [])
ss.setdefault("dark", False)


def new_chat():
    cid = str(uuid.uuid4())[:8]
    ss.chats[cid] = {"title": "New chat", "msgs": []}
    ss.current = cid


if ss.current is None:
    new_chat()

# ---------- theme (neutral + green, no blue) ----------
dark = ss.dark
if dark:
    bg, panel, text, muted, accent, border = "#121212", "#1e1e1e", "#f5f5f5", "#b3b3b3", "#22c55e", "#333333"
else:
    bg, panel, text, muted, accent, border = "#fafaf9", "#ffffff", "#1c1917", "#57534e", "#15803d", "#e7e5e4"
st.markdown(f"""<style>
.stApp, header[data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"] {{background:{bg} !important;}}
section[data-testid="stSidebar"] {{background:{panel}; border-right:1px solid {border};}}
.stApp, .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp label, .stApp span, .stApp li,
.stApp div[data-testid="stMarkdownContainer"] {{color:{text} !important;}}
[data-testid="stChatMessage"] {{background:{panel}; border:1px solid {border}; border-radius:14px; padding:12px;}}
.stButton button {{background:{panel} !important; color:{text} !important; border:1px solid {border} !important;
  border-radius:10px;}}
.stButton button:hover {{border-color:{accent} !important; color:{accent} !important;}}
.stButton button p {{color:inherit !important;}}
[data-testid="stChatInput"], [data-testid="stChatInput"] textarea {{background:{panel} !important; color:{text} !important;}}
[data-testid="stChatInput"] {{border:1px solid {border} !important;}}
[data-testid="stAlert"] {{background:{panel} !important; border:1px solid {border}; border-left:4px solid {accent};}}
[data-testid="stExpander"] {{background:{panel}; border:1px solid {border}; border-radius:10px;}}
.src {{font-size:0.85rem; color:{muted} !important; border-left:3px solid {accent}; padding:6px 10px; margin:6px 0;}}
.src a {{color:{accent} !important;}}
.badge {{display:inline-block; background:{accent}; color:#fff !important; border-radius:6px; padding:0 6px;
  font-size:0.75rem; margin-right:6px; font-weight:600;}}
.hero {{text-align:center; padding:4px 0 12px 0;}}
.hero svg {{width:56px; height:56px; stroke:{accent};}}
.hero h1 {{margin:4px 0 0 0;}}
.hero small {{color:{muted} !important;}}
</style>""", unsafe_allow_html=True)

LOGO = """<svg viewBox="0 0 24 24" fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="11" r="2"/>
<path d="M6 16c.6-1.4 1.5-2 2.5-2s1.9.6 2.5 2"/><path d="M14 10h4M14 13h4"/></svg>"""


@st.cache_resource
def get_engine():
    df, path = load_kb()
    return Engine(df), path


try:
    eng, kb_path = get_engine()
except Exception:
    st.error("Knowledge base could not be loaded."); st.stop()


def esc(t):
    import html
    return html.escape(str(t))


def render(msg):
    """msg = stored assistant result dict (plain data only)."""
    st.markdown(esc(msg["text"]))
    if msg.get("conflict"):
        st.warning(icon=":material/warning:", body="Sources disagree. Showing the newest official source first. "
                   "Please confirm on dlims.punjab.gov.pk.")
        for r in msg["conflict"]:
            st.markdown(f"<div class='src'><b>{esc(r['id'])}</b> ({esc(r['date'])}): {esc(r['text'])}</div>",
                        unsafe_allow_html=True)
    if msg.get("sources"):
        with st.expander("Top 3 sources", expanded=True, icon=":material/menu_book:"):
            for r in msg["sources"]:
                st.markdown(f"<div class='src'><span class='badge'>{esc(r['id'])}</span>"
                            f"score {r['score']:.2f} · {esc(r['title'])}<br>"
                            f"<a href='{esc(r['url'])}' target='_blank'>{esc(r['url'])}</a></div>",
                            unsafe_allow_html=True)


def to_plain(res):
    out = {"role": "assistant", "text": res["text"]}
    if "hits" in res:
        out["sources"] = [{"id": eng.df.iloc[i]["id"], "title": eng.df.iloc[i]["title"],
                           "url": eng.df.iloc[i]["source_url"], "score": sc} for i, sc in res["hits"][:3]]
    if res.get("conflict"):
        out["conflict"] = [{"id": r["id"], "date": r["last_updated"], "text": r["text"]} for r in res["conflict"]]
    return out


# ---------- sidebar ----------
with st.sidebar:
    st.markdown(f"<div class='hero'>{LOGO}<h3>License Sahulat</h3></div>", unsafe_allow_html=True)
    if st.button("New chat", icon=":material/add:", use_container_width=True):
        new_chat(); st.rerun()
    st.toggle(":material/dark_mode: Dark mode", key="dark")
    page = st.radio("Page", ["Chat", "Admin"], horizontal=True)
    st.markdown("**History**")
    for cid, c in reversed(list(ss.chats.items())):
        icon = ":material/chat_bubble:" if cid == ss.current else ":material/chat_bubble_outline:"
        if st.button(c["title"][:28], key=f"h_{cid}", icon=icon, use_container_width=True):
            ss.current = cid; st.rerun()
    st.caption(f"{len(eng.df)} passages loaded")

chat = ss.chats[ss.current]

if page == "Chat":
    st.markdown(f"<div class='hero'>{LOGO}<h1>License Sahulat</h1>"
                "<small>Punjab driving licence guide · English · اردو · Roman Urdu</small></div>",
                unsafe_allow_html=True)
    if not chat["msgs"]:
        st.info(icon=":material/lightbulb:", body="Ask about learner permits, fees, renewal, documents, tests or fines.\n\n"
                "Misal: *bike licence ki fee kitni hai?*")
    for m in chat["msgs"]:
        with st.chat_message(m["role"], avatar=":material/person:" if m["role"] == "user" else ":material/support_agent:"):
            if m["role"] == "user":
                st.markdown(esc(m["text"]))
            else:
                render(m)

    q = st.chat_input("Apna sawal likhein… (max 500 characters)")
    if q is not None:
        cq = clean_input(q)
        chat["msgs"].append({"role": "user", "text": cq or "(empty)"})
        if chat["title"] == "New chat" and cq:
            chat["title"] = mask_pii(cq)
        now = time.time()
        ss.times = [t for t in ss.times if now - t < 60]
        if len(ss.times) >= 10:
            reply = {"role": "assistant", "text": "Too many questions. Please wait a minute."}
        else:
            ss.times.append(now)
            try:
                res = eng.answer(q)
                logging.info("q=%s type=%s", mask_pii(cq), res["type"])
                reply = to_plain(res)
            except Exception:
                reply = {"role": "assistant", "text": "Something went wrong. Please try again."}
        chat["msgs"].append(reply)
        st.rerun()
else:
    st.title(":material/lock: Admin")
    pw = st.text_input("Password", type="password")
    if pw and pw == st.secrets.get("ADMIN_PASSWORD", None):
        edited = st.data_editor(eng.df[["id", "title", "text", "source_url", "last_updated", "language"]],
                                num_rows="dynamic")
        if st.button("Save KB"):
            edited.to_csv(kb_path, index=False)
            st.cache_resource.clear(); st.success("Saved. Index rebuilt.")
    elif pw:
        st.error("Wrong password.")
