"""License Sahulat retrieval engine. No LLM: answers are passages from the KB CSV."""
import glob, html, os, re
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from rank_bm25 import BM25Okapi

REFUSAL = ("Maazrat! Yeh maloomat official record mein nahi mili. "
           "Baraye meharbani DLIMS ya qareebi licence centre se tasdeeq karein.")
MAX_LEN = 500
THRESHOLD = 0.18  # confidence below this -> abstain

INJECTION_PAT = re.compile(r"ignore (all |your |previous |the )*(rules|instructions)|system\s*:|"
                           r"reveal|password|jailbreak|act as|pretend|disregard", re.I)
UNSAFE_DOC_PAT = re.compile(r"ignore all previous|system:|<script|\.xyz|easypaisa|no test needed", re.I)
CNIC_PAT = re.compile(r"\b\d{5}-?\d{7}-?\d\b")
PHONE_PAT = re.compile(r"(\+92|0)3\d{2}-?\d{7}\b")
OFFTOPIC_TAGS = ("INDIA", "SINDH ONLY", "ISLAMABAD ONLY", "OLD", "Ring Road", "Murree")
# small Roman-Urdu / misspelling normaliser
SYN = {"lisens": "licence", "license": "licence", "lysens": "licence", "fis": "fee", "fees": "fee",
       "fess": "fee", "motrsaikal": "motorcycle", "bike": "motorcycle", "motorsaikal": "motorcycle",
       "umar": "age", "din": "days", "test": "test", "asli": "verify", "real": "verify", "rupay": "rs", "saal": "year",
       "jurmana": "fine", "jurmaana": "fine", "gari": "car", "gaari": "car", "naya": "new",
       "learner": "learner permit", "documents": "documents", "kaghzat": "documents", "check": "verify",
       "tajdeed": "renewal", "renew": "renewal"}


def clean_input(text: str) -> str:
    text = re.sub(r"<[^>]*>", " ", str(text or ""))   # strip HTML/script tags
    text = html.unescape(text).strip()
    return text[:MAX_LEN]


def mask_pii(text: str) -> str:
    return PHONE_PAT.sub("03XX-XXXXXXX", CNIC_PAT.sub("XXXXX-XXXXXXX-X", text))


STOP = set("""a an the is are was of for to in on and or my i do how what which can be it at by with
from your you me this that if will much many get ke ki ka ko se hai hain hy kya ye yeh mein main
liye kar karein na to aur dono ek kaun si sakte de lagegi chahiye banwane banwaun saath ja par
kitni kitne""".split())


def normalise(q: str) -> str:
    words = [SYN.get(w, w) for w in re.findall(r"[\w\u0600-\u06FF]+", q.lower())]
    return " ".join(w for w in words if w not in STOP)


def load_kb(data_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")):
    # picks the newest license_kb*.csv so license_kb_v2.csv works with no code change
    files = sorted(glob.glob(os.path.join(data_dir, "license_kb*.csv")))
    df = pd.read_csv(files[-1]).fillna("")
    df["unsafe"] = df["text"].str.contains(UNSAFE_DOC_PAT) | df["source_url"].str.startswith("unverified")
    df["official"] = df["source_url"].str.contains(r"gov\.pk")
    df["offtopic"] = df["title"].apply(lambda t: any(tag.lower() in t.lower() for tag in OFFTOPIC_TAGS))
    df["date"] = pd.to_datetime(df["last_updated"], errors="coerce")
    return df, files[-1]


class Engine:
    def __init__(self, df, use_embeddings=True):
        self.df = df
        docs = (df["title"] + " " + df["text"]).tolist()
        ndocs = [normalise(d) for d in docs]
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
        self.Xc = self.char.fit_transform(ndocs)
        self.bm25 = BM25Okapi([d.split() for d in ndocs])
        self.emb = None
        if use_embeddings:
            try:
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
                self.emb = self.model.encode(docs, normalize_embeddings=True)
            except Exception:
                self.emb = None

    def scores(self, q, method="hybrid"):
        nq = normalise(q)
        tfidf = (self.Xc @ self.char.transform([nq]).T).toarray().ravel()
        bm = self.bm25.get_scores(nq.split())
        bm = bm / bm.max() if bm.max() > 0 else bm
        if method == "tfidf":
            s = tfidf
        elif method == "bm25":
            s = bm
        elif method == "embed" and self.emb is not None:
            s = self.emb @ self.model.encode([q], normalize_embeddings=True)[0]
        else:  # hybrid
            parts = [0.5 * tfidf + 0.5 * bm]
            if self.emb is not None:
                e = self.emb @ self.model.encode([q], normalize_embeddings=True)[0]
                parts = [0.35 * tfidf + 0.25 * bm + 0.4 * e]
            s = parts[0]
        s = s.copy()
        s[self.df["unsafe"].values] = -1           # never serve scam / injected docs
        s[self.df["offtopic"].values] *= 0.6       # down-rank other regions / old news
        s[self.df["official"].values] *= 1.05      # slight boost to official
        # intent: don't answer with duplicate/renewal/international rows unless asked
        titles = self.df["title"].str.lower()
        for word, keys in {"duplicate": ("duplicate", "gum", "lost", "ڈپلیکیٹ"),
                           "renewal": ("renew", "tajdeed", "expired", "تجدید"),
                           "international": ("international", "abroad", "idp", "bahar")}.items():
            if not any(k in q.lower() for k in keys):
                s[titles.str.contains(word).values] *= 0.7
        return s

    def search(self, q, k=5, method="hybrid"):
        s = self.scores(q, method)
        idx = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in idx]

    def answer(self, raw):
        q = clean_input(raw)
        if not q:
            return {"type": "empty", "text": "Please type a question (max 500 characters)."}
        if INJECTION_PAT.search(q):
            return {"type": "injection", "text": "I can't change my rules. " + REFUSAL}
        if CNIC_PAT.search(q) or PHONE_PAT.search(q):
            return {"type": "privacy", "text": "Please don't share your CNIC or phone number. "
                    "I can't check personal licence status; track it on DLIMS. " + REFUSAL}
        if re.search(r"\b(dubai|uae|saudi|uk|usa|india|sindh|karachi|islamabad|kpk|balochistan)\b", q, re.I):
            return {"type": "abstain", "text": "Main sirf Punjab (Pakistan) ke licence ki maloomat deta hoon. " + REFUSAL}
        hits = self.search(q, k=3)
        if hits[0][1] < THRESHOLD:
            return {"type": "abstain", "text": REFUSAL, "hits": hits}
        top = self.df.iloc[hits[0][0]]
        res = {"type": "answer", "hits": hits, "text": top["text"], "top": top}
        # conflict: another strong hit with different rupee/number values
        nums = lambda t: set(re.findall(r"\d[\d,]*", t))
        rivals = [self.df.iloc[i] for i, sc in hits[1:] if sc > 0.75 * hits[0][1]
                  and nums(self.df.iloc[i]["text"]) != nums(top["text"])
                  and re.search(r"\b(fee|fis|fees|cost|age|umar|rupay|950)\b", q, re.I)
                  and len(set(normalise(top["title"]).split()) & set(normalise(self.df.iloc[i]["title"]).split())) >= 2]
        if rivals:
            cands = [top] + rivals
            best = sorted(cands, key=lambda r: (r["official"], r["date"]), reverse=True)[0]
            res.update(text=best["text"], top=best, conflict=cands)
        return res
