"""License Sahulat - Punjab driving licence guide (retrieval only, no LLM)."""
import logging, time
import pandas as pd
import streamlit as st
from engine import Engine, load_kb, mask_pii, clean_input

st.set_page_config(page_title="License Sahulat", page_icon="🚗")
logging.basicConfig(filename="chat.log", level=logging.INFO)


@st.cache_resource
def get_engine():
    df, path = load_kb()
    return Engine(df), path


def render_answer(res, eng):
    st.markdown(res["text"])
    if res.get("conflict"):
        st.warning("⚠️ Sources disagree. Showing the newest official source first. "
                   "Please confirm on dlims.punjab.gov.pk.")
        for r in res["conflict"]:
            st.caption(f"{r['id']} ({r['last_updated']}): {r['text']} — {r['source_url']}")
    if "hits" in res:
        st.markdown("**Top 3 sources**")
        for i, sc in res["hits"][:3]:
            r = eng.df.iloc[i]
            st.caption(f"{r['id']} · score {sc:.2f} · {r['title']} · [{r['source_url']}]({r['source_url']})")


try:
    eng, kb_path = get_engine()
except Exception as e:
    st.error("Knowledge base could not be loaded."); st.stop()

page = st.sidebar.radio("Page", ["Chat", "Admin"])
st.sidebar.caption(f"KB: {kb_path} · {len(eng.df)} passages")

if page == "Chat":
    st.title("🚗 License Sahulat")
    st.caption("Punjab driving licence guide · English, اردو, Roman Urdu")
    # rate limit: 10 questions per minute per session
    st.session_state.setdefault("times", [])
    q = st.chat_input("Apna sawal likhein… (max 500 characters)")
    if q is not None:
        now = time.time()
        st.session_state.times = [t for t in st.session_state.times if now - t < 60]
        with st.chat_message("user"):
            st.write(clean_input(q) or "(empty)")
        with st.chat_message("assistant"):
            if len(st.session_state.times) >= 10:
                st.error("Too many questions. Please wait a minute.")
            else:
                st.session_state.times.append(now)
                try:
                    res = eng.answer(q)
                    logging.info("q=%s type=%s", mask_pii(clean_input(q)), res["type"])
                    render_answer(res, eng)
                except Exception:
                    st.error("Something went wrong. Please try again.")
else:
    st.title("Admin")
    pw = st.text_input("Password", type="password")
    if pw and pw == st.secrets.get("ADMIN_PASSWORD", None):
        edited = st.data_editor(eng.df[["id", "title", "text", "source_url", "last_updated", "language"]],
                                num_rows="dynamic")
        if st.button("Save KB"):
            edited.to_csv(kb_path, index=False)
            st.cache_resource.clear(); st.success("Saved. Index rebuilt.")
    elif pw:
        st.error("Wrong password.")
