"""Recipe recommender: latent-semantic embeddings over recipe text.

Each recipe becomes a TF-IDF vector over its title, ingredients and category
tags, reduced to a dense 64-dimensional embedding with truncated SVD (LSA).
Cosine similarity between embeddings gives "recipes like this one". The top
neighbours are precomputed for instant lookup; the vectorizer and reducer are
saved so the API can also embed a free-text query on the fly.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "backend" / "artifacts"
DIM = 64
TOPK = 12


def doc_text(r: dict) -> str:
    # title carries the most signal, so weight it by repetition
    title = (r["title"] + " ") * 3
    cats = " ".join(r.get("categories", []))
    return f"{title} {' '.join(r['ing_keys'])} {cats}".lower()


def main() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    recipes = json.load(open(ROOT / "data" / "recipes.json", encoding="utf-8"))
    corpus = [doc_text(r) for r in recipes]

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2),
                          min_df=3, max_df=0.5, sublinear_tf=True)
    X = vec.fit_transform(corpus)
    svd = TruncatedSVD(n_components=DIM, random_state=42)
    emb = normalize(svd.fit_transform(X))
    print(f"tfidf: {X.shape}  explained variance: {svd.explained_variance_ratio_.sum():.3f}")

    # cosine neighbours (emb is L2 normalized, so dot product = cosine)
    sims = emb @ emb.T
    np.fill_diagonal(sims, -1)
    similar = {}
    for i in range(len(recipes)):
        idx = np.argpartition(sims[i], -TOPK)[-TOPK:]
        idx = idx[np.argsort(sims[i][idx])[::-1]]
        similar[str(i)] = [{"id": int(j), "score": round(float(sims[i][j]), 3)}
                           for j in idx]

    joblib.dump({"vectorizer": vec, "svd": svd, "emb": emb,
                 "titles": [r["title"] for r in recipes]},
                ARTIFACTS / "recommender.joblib")
    (ARTIFACTS / "similar.json").write_text(json.dumps(similar))

    # quick sanity check
    probe = next(i for i, r in enumerate(recipes) if "chicken" in r["title"].lower())
    print(f"\nLike '{recipes[probe]['title']}':")
    for s in similar[str(probe)][:5]:
        print(f"   {s['score']:.3f}  {recipes[s['id']]['title']}")


if __name__ == "__main__":
    main()
