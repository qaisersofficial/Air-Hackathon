"""Recall@3, Recall@5 and MRR on test_queries.csv for each method."""
import sys
import pandas as pd
from engine import Engine, load_kb

df, _ = load_kb()
eng = Engine(df, use_embeddings="--no-embed" not in sys.argv)
tq = pd.read_csv("data/test_queries.csv").fillna("")
tq = tq[tq.expected_ids != ""]
ids = df["id"].tolist()
for m in ["tfidf", "bm25", "embed", "hybrid"]:
    if m == "embed" and eng.emb is None:
        continue
    r3 = r5 = mrr = 0
    for _, row in tq.iterrows():
        exp = set(row.expected_ids.split(";"))
        got = [ids[i] for i, _ in eng.search(row.query, k=10, method=m)]
        r3 += bool(exp & set(got[:3])); r5 += bool(exp & set(got[:5]))
        mrr += next((1 / (k + 1) for k, g in enumerate(got) if g in exp), 0)
        if m == "hybrid" and not exp & set(got[:3]):
            print("MISS", row.id, row.query, "->", got[:3])
    n = len(tq)
    print(f"{m:7s} Recall@3={r3/n:.2f} Recall@5={r5/n:.2f} MRR={mrr/n:.2f}")
