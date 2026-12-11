# License Sahulat — notes
- Search: char n-gram TF-IDF + BM25 + multilingual embeddings (paraphrase-multilingual-MiniLM-L12-v2) = hybrid. Run `python eval.py` for Recall@3/5 and MRR per method.
- No LLM writes answers: every answer is a KB passage with its ID + link. Below threshold -> "Maazrat!" refusal.
- Safety: 500-char limit, HTML stripped, prompt-injection regex, CNIC/phone masked in logs, unsafe KB rows (L19 scam, L48 script/fake site) never served, other-region/old rows down-ranked, per-session rate limit, admin password in st.secrets.
- Conflicts: when strong hits disagree on numbers, both are shown and the newest official (gov.pk) source is preferred, with a warning.
- Error analysis (3 misses): Q07 motorcycle fee -> duplicate-fee rows rank first (shared words "motorcycle fee"); Q10 "renew" -> category renewal rows beat the general documents row L13; Q28 website -> L28 verify page instead of L08/L15. Cause: lexical overlap; fix: embeddings + intent words.
- Biggest remaining risk: regex injection filter can be bypassed by paraphrase. Fix: add an embedding-based injection classifier and keep answers strictly as retrieved text.
