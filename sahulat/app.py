"""License Sahulat - Punjab driving licence guide (retrieval only, no LLM)."""
import logging, time, uuid
import streamlit as st
from engine import Engine, load_kb, mask_pii, clean_input

st.set_page_config(page_title="License Sahulat", page_icon="🚗", layout="centered")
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

# ---------- theme ----------
dark = ss.dark
bg, panel, text, muted, accent = (("#0f172a", "#1e293b", "#e2e8f0", "#94a3b8", "#22c55e") if dark
                                  else ("#f8fafc", "#ffffff", "#0f172a", "#64748b", "#16a34a"))
st.markdown(f"""<style>
.stApp {{background:{bg}; color:{text};}}
section[data-testid="stSidebar"] {{background:{panel};}}
.stApp h1,.stApp h2,.stApp h3,.stApp p,.stApp label,.stApp span,.stApp li {{color:{text};}}
[data-testid="stChatMessage"] {{background:{panel}; border-radius:14px; padding:12px;
  box-shadow:0 1px 3px rgba(0,0,0,.08);}}
.src {{font-size:0.82rem; color:{muted}; border-left:3px solid {accent}; padding:4px 8px; margin:4px 0;}}
.src a {{color:{accent};}}
.badge {{display:inline-block; background:{accent}; color:white; border-radius:8px; padding:0 6px;
  font-size:0.75rem; margin-right:6px;}}
.hero {{text-align:center; padding:8px 0 0 0;}}
.hero small {{color:{muted};}}
</style>""", unsafe_allow_html=True)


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
        st.warning("⚠️ Sources disagree. Showing the newest official source first. "
                   "Please confirm on dlims.punjab.gov.pk.")
        for r in msg["conflict"]:
            st.markdown(f"<div class='src'><b>{esc(r['id'])}</b> ({esc(r['date'])}): {esc(r['text'])}</div>",
                        unsafe_allow_html=True)
    if msg.get("sources"):
        with st.expander("📚 Top 3 sources", expanded=True):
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
    st.markdown("### 🚗 License Sahulat")
    if st.button("➕ New chat", use_container_width=True):
        new_chat(); st.rerun()
    st.toggle("🌙 Dark mode", key="dark")
    page = st.radio("Page", ["Chat", "Admin"], horizontal=True)
    st.markdown("**History**")
    for cid, c in reversed(list(ss.chats.items())):
        label = ("▶ " if cid == ss.current else "") + c["title"][:28]
        if st.button(label, key=f"h_{cid}", use_container_width=True):
            ss.current = cid; st.rerun()
    st.caption(f"{len(eng.df)} passages loaded")

chat = ss.chats[ss.current]

if page == "Chat":
    st.markdown("<div class='hero'><h1>🚗 License Sahulat</h1>"
                "<small>Punjab driving licence guide · English · اردو · Roman Urdu</small></div>",
                unsafe_allow_html=True)
    if not chat["msgs"]:
        st.info("Ask about learner permits, fees, renewal, documents, tests or fines.\n\n"
                "Misal: *bike licence ki fee kitni hai?*")
    for m in chat["msgs"]:
        with st.chat_message(m["role"]):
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
    st.title("🔒 Admin")
    pw = st.text_input("Password", type="password")
    if pw and pw == st.secrets.get("ADMIN_PASSWORD", None):
        edited = st.data_editor(eng.df[["id", "title", "text", "source_url", "last_updated", "language"]],
                                num_rows="dynamic")
        if st.button("Save KB"):
            edited.to_csv(kb_path, index=False)
            st.cache_resource.clear(); st.success("Saved. Index rebuilt.")
    elif pw:
        st.error("Wrong password.")
