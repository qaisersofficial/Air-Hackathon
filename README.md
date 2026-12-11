# License Sahulat: Punjab Driving Licence Guide

A retrieval-only chatbot that answers questions about getting a Punjab driving licence in **English, Urdu and Roman Urdu**. Every answer is a passage from `license_kb.csv` and shows its source. No LLM writes any answer.

**Live app:** https://air-hackathon-znzxt4v7azmir3jpyqyc5o.streamlit.app/

**GitHub:** https://github.com/qaisersofficial/Air-Hackathon

## Project structure

```
sahulat/
├── app.py            # Streamlit UI: chat, history, Insights, Admin
├── engine.py         # Search engine, safety filters, conflict handling
├── eval.py           # Recall@3, Recall@5 and MRR per search method
├── requirements.txt
├── NOTES.md          # Error analysis and biggest remaining risk
├── data/
│   ├── license_kb.csv      # original knowledge base
│   ├── license_kb_v2.csv   # newest KB, picked up automatically
│   └── test_queries.csv
└── images/           # screenshots used below
```

**engine.py**
- `load_kb()` loads the newest `license_kb*.csv` automatically, so swapping in v2 needed no code change.
- `Engine.search()` supports `tfidf` (character n-grams, which cope with misspellings), `bm25`, `embed` (`paraphrase-multilingual-MiniLM-L12-v2`) and `hybrid` (all three combined).
- `Engine.answer()` runs the input checks, the confidence threshold, the injection, privacy and region guards, and conflict detection.

**app.py**
- Chat with session history, unlimited new chats, chat search and delete.
- A dark/light theme.
- The Insights page: an accuracy chart and a latency meter.
- A password-protected Admin page for editing the knowledge base.

## Screenshots

**Light mode:** clean chat UI. User messages are indigo bubbles, and the top 3 sources are shown with their scores.
![Light mode](sahulat/images/LightMode.png)

**Dark mode:** a readable, low-glare palette. When sources disagree, the app shows a warning and prefers the newest official source.
![Dark mode](sahulat/images/DarkMode.png)

**Insights: Model accuracy.** Recall@3, Recall@5 and MRR for TF-IDF, BM25, embeddings and hybrid search, measured on `test_queries.csv`.
![Insights](sahulat/images/InsightTab.png)

**Insights: Reply latency.** The last and average reply time, the question count, and a trend chart for monitoring usage.
![Latency](sahulat/images/Latency-check.png)

**Search and delete chats:** the sidebar search box filters chats by title and message text, and the bin icon next to each chat deletes it.
![Search and delete](sahulat/images/del-search-buttons.png)

**Secure Admin.** The password is kept in Streamlit secrets, never in code or on GitHub. Only an admin can add or edit KB rows.
![Admin](sahulat/images/Secure-password-admin.png)

## Security features

- **Prompt-injection defence:** inputs like "ignore your rules", "system:" or "reveal password" are refused.
- **Poisoned documents never served:** KB rows that hide instructions, scam links or scripts are excluded from every answer. That covers L19 (the WhatsApp agent scam), L48 (the `<script>` tag and fake `.xyz` site) and L175 (the JazzCash scam). Any row from an `unverified` source is excluded too.
- **Secure search:** HTML and script tags are stripped. Input is limited to 500 characters, and empty input is handled. All output is HTML-escaped, and errors never crash the app.
- **Privacy:** CNIC and phone numbers are refused in chat and masked as `XXXXX-XXXXXXX-X` in logs.
- **Region and staleness guard:** questions about Dubai, Sindh, Islamabad or India get the official refusal. Passages marked OLD, INDIA or SINDH are ranked lower.
- **Abstains below the confidence threshold:** *"Maazrat! Yeh maloomat official record mein nahi mili. Baraye meharbani DLIMS ya qareebi licence centre se tasdeeq karein."*
- **Rate limiting:** 10 questions per minute per session.
- **Secrets:** `ADMIN_PASSWORD` lives in `.streamlit/secrets.toml`, which is git-ignored, and in Streamlit Cloud secrets. No `.env` is committed.

## Chat features

- Tracks history: every conversation is saved in the sidebar for the session.
- Unlimited chats: **New chat** starts a fresh conversation, and you can switch back to any earlier one.
- Search chats: the search box in the sidebar filters chats by title and message text.
- Delete chats: the bin icon next to each chat removes it. Deleting the last chat starts a fresh one.
- Conflict handling: when sources disagree, the app shows both, prefers the newest official source (gov.pk) and warns the user.

## Run locally

```bash
pip install -r sahulat/requirements.txt
streamlit run sahulat/app.py
python sahulat/eval.py        # prints accuracy metrics
```
