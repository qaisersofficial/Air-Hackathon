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

# ---------- theme ----------
dark = ss.dark
if dark:
    bg, panel, border, prim, ptext, link, text, muted = ("#0B0F19", "#151C2C", "#263147", "#6366F1",
                                                         "#F8FAFC", "#38BDF8", "#F1F5F9", "#94A3B8")
    warnbg = "#2A2414"
else:
    bg, panel, border, prim, ptext, link, text, muted = ("#F8FAFC", "#FFFFFF", "#E2E8F0", "#4F46E5",
                                                         "#FFFFFF", "#0284C7", "#0F172A", "#64748B")
    warnbg = "#FEF9C3"
st.markdown(f"""<style>
.stApp, header[data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"] {{background:{bg} !important;}}
section[data-testid="stSidebar"] {{background:{panel} !important; border-right:1px solid {border};}}
.stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp label, .stApp span, .stApp li, .stApp summary,
.stApp div[data-testid="stMarkdownContainer"] {{color:{text} !important;}}
[data-testid="stChatMessage"] {{background:{panel}; border:1px solid {border}; border-radius:16px; padding:12px;}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has(.usr) {{background:{prim} !important; border-color:{prim};}}
[data-testid="stChatMessage"]:has(.usr) * {{color:{ptext} !important;}}
[data-testid="stChatMessageAvatarCustom"], [data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessageAvatarAssistant"] {{background:{bg} !important; color:{prim} !important;}}
.stButton button {{background:{panel} !important; color:{text} !important; border:1px solid {border} !important; border-radius:10px;}}
.stButton button:hover {{border-color:{prim} !important; color:{prim} !important;}}
.stButton button p {{color:inherit !important;}}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div, [data-testid="stChatInput"] div,
[data-testid="stChatInputTextArea"] {{background:{panel} !important; border-color:{border} !important;}}
[data-testid="stChatInput"] {{border:1px solid {border} !important; border-radius:14px !important;}}
[data-testid="stChatInput"]:focus-within {{border-color:{prim} !important;}}
[data-testid="stChatInputSubmitButton"] {{background:{prim} !important; color:{ptext} !important;}}
[data-testid="stMetric"] {{background:{panel}; border:1px solid {border}; border-radius:10px; padding:8px;}}
[data-testid="stChatInput"] textarea {{background:{panel} !important; color:{text} !important;}}
[data-testid="stChatInput"] textarea::placeholder {{color:{muted} !important;}}
[data-testid="stAlert"], [data-testid="stAlert"] > div {{background:{warnbg} !important; border-radius:10px;}}
[data-testid="stAlert"] * {{color:{text} !important;}}
[data-testid="stExpander"], [data-testid="stExpander"] details, [data-testid="stExpander"] summary
 {{background:{panel} !important; border-color:{border} !important; border-radius:10px;}}
.src {{font-size:0.86rem; color:{muted} !important; border-left:3px solid {link}; padding:6px 10px; margin:6px 0;}}
.src * {{color:{muted} !important;}}
.src a {{color:{link} !important;}}
.badge {{display:inline-block; background:{link}; color:{bg} !important; border-radius:6px; padding:0 6px;
  font-size:0.75rem; margin-right:6px; font-weight:600;}}
.hero {{text-align:center; padding:4px 0 12px 0;}}
.hero svg {{width:52px; height:52px; stroke:{prim};}}
.hero h1 {{margin:4px 0 0 0;}}
.hero small, .muted {{color:{muted} !important;}}
</style>""", unsafe_allow_html=True)

LOGO = """<svg viewBox="0 0 24 24" fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="8.5" cy="11" r="2"/>
<path d="M6 16c.6-1.4 1.5-2 2.5-2s1.9.6 2.5 2"/><path d="M14 10h4M14 13h4"/></svg>"""


@st.cache_resource
def get_engine():
    df, path = load_kb()
    return Engine(df), path


@st.cache_data
def get_accuracy():
    import pandas as pd, os
    tq = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "test_queries.csv")).fillna("")
    tq = tq[tq.expected_ids != ""]
    ids = eng.df["id"].tolist(); rows = []
    methods = ["tfidf", "bm25"] + (["embed"] if eng.emb is not None else []) + ["hybrid"]
    for m in methods:
        r3 = r5 = mrr = 0
        for _, r in tq.iterrows():
            exp = set(r.expected_ids.split(";"))
            got = [ids[i] for i, _ in eng.search(r.query, k=10, method=m)]
            r3 += bool(exp & set(got[:3])); r5 += bool(exp & set(got[:5]))
            mrr += next((1 / (k + 1) for k, g in enumerate(got) if g in exp), 0)
        n = len(tq); rows.append({"method": m, "Recall@3": r3 / n, "Recall@5": r5 / n, "MRR": mrr / n})
    return pd.DataFrame(rows)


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
    page = st.radio("Page", ["Chat", "Insights", "Admin"], horizontal=True)
    st.markdown("**History**")
    search = st.text_input("Search chats", placeholder="Search chats...", label_visibility="collapsed",
                           icon=":material/search:")
    for cid, c in reversed(list(ss.chats.items())):
        hay = c["title"] + " " + " ".join(m["text"] for m in c["msgs"])
        if search and search.lower() not in hay.lower():
            continue
        col1, col2 = st.columns([5, 1], vertical_alignment="center")
        icon = ":material/chat_bubble:" if cid == ss.current else ":material/chat_bubble_outline:"
        if col1.button(c["title"][:24], key=f"h_{cid}", icon=icon, use_container_width=True):
            ss.current = cid; st.rerun()
        if col2.button("", key=f"d_{cid}", icon=":material/delete:", help="Delete chat"):
            del ss.chats[cid]
            if ss.current == cid:
                ss.current = next(reversed(list(ss.chats)), None)
                if ss.current is None:
                    new_chat()
            st.rerun()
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
                st.markdown(f"<span class='usr'>{esc(m['text'])}</span>", unsafe_allow_html=True)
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
                t0 = time.perf_counter()
                res = eng.answer(q)
                ss.setdefault("latency", []).append((time.perf_counter() - t0) * 1000)
                logging.info("q=%s type=%s", mask_pii(cq), res["type"])
                reply = to_plain(res)
            except Exception:
                reply = {"role": "assistant", "text": "Something went wrong. Please try again."}
        chat["msgs"].append(reply)
        st.rerun()
elif page == "Insights":
    import altair as alt
    st.title(":material/insights: Insights")
    tab1, tab2 = st.tabs([":material/bar_chart: Model accuracy", ":material/speed: Reply latency"])
    with tab1:
        acc = get_accuracy().melt("method", var_name="metric", value_name="score")
        ch = alt.Chart(acc).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("method:N", title=None), xOffset="metric:N",
            y=alt.Y("score:Q", scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("metric:N", scale=alt.Scale(range=[prim, link, muted])),
            tooltip=["method", "metric", alt.Tooltip("score:Q", format=".2f")]).properties(height=320)
        ch = ch.configure(background=bg).configure_view(stroke=None).configure_axis(
            labelColor=text, titleColor=text, gridColor=border, domainColor=border).configure_legend(
            labelColor=text, titleColor=text)
        st.altair_chart(ch, use_container_width=True)
        st.dataframe(get_accuracy().round(2), hide_index=True, use_container_width=True)
        st.caption("Evaluated on test_queries.csv (answerable rows). Hybrid = TF-IDF + BM25 + embeddings.")
    with tab2:
        lat = ss.get("latency", [])
        if lat:
            c1, c2, c3 = st.columns(3)
            c1.metric("Last reply", f"{lat[-1]:.0f} ms"); c2.metric("Average", f"{sum(lat)/len(lat):.0f} ms")
            c3.metric("Questions", len(lat))
            import pandas as pd
            ld = pd.DataFrame({"question": range(1, len(lat) + 1), "ms": lat})
            lc = alt.Chart(ld).mark_line(point=True, color=prim).encode(x="question:Q", y="ms:Q").properties(height=280)
            st.altair_chart(lc.configure(background=bg).configure_view(stroke=None).configure_axis(
                labelColor=text, titleColor=text, gridColor=border, domainColor=border), use_container_width=True)
        else:
            st.info("Ask a question in Chat to see latency.")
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
