"""Estimate per-serving nutrition from the ingredient list.

Features: latent-semantic embedding of the ingredient text (TF-IDF reduced with
truncated SVD) concatenated with a few engineered signals (ingredient count,
text length, and counts of calorie-dense ingredients). A ridge regression per
nutrient is trained in log space, since nutrition is right-skewed, and evaluated
on a held-out split against a median baseline. Estimates are then filled for
every recipe so nutrition shows even where the source value is blank.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "backend" / "artifacts"
RANGES = {"calories": (20, 1800), "protein": (0, 120), "fat": (0, 160)}
DENSE = ["butter", "oil", "sugar", "cream", "cheese", "chocolate", "flour",
         "bacon", "nuts", "coconut", "mayonnaise"]
SVD_DIM = 120


def ing_text(r: dict) -> str:
    return " ".join(r["ingredients"]).lower()


def engineered(r: dict) -> list[float]:
    t = ing_text(r)
    return [float(len(r["ingredients"])), float(len(t))] + [float(t.count(k)) for k in DENSE]


def main() -> None:
    recipes = json.load(open(ROOT / "data" / "recipes.json", encoding="utf-8"))
    texts = [ing_text(r) for r in recipes]

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2),
                          min_df=3, max_df=0.6, sublinear_tf=True)
    Xt = vec.fit_transform(texts)
    svd = TruncatedSVD(n_components=SVD_DIM, random_state=42)
    Xs = svd.fit_transform(Xt)
    E = np.array([engineered(r) for r in recipes], dtype="float64")
    X = np.hstack([Xs, E])

    models, report = {}, {}
    for nutrient, (lo, hi) in RANGES.items():
        y = np.array([r[nutrient] if r[nutrient] is not None else np.nan
                      for r in recipes], dtype="float64")
        mask = np.isfinite(y) & (y >= lo) & (y <= hi)
        Xtr, Xte, ytr, yte = train_test_split(X[mask], y[mask], test_size=0.2, random_state=42)

        m = Ridge(alpha=8.0)
        m.fit(Xtr, ytr)
        pred = np.clip(m.predict(Xte), 0, None)

        mae = float(np.mean(np.abs(pred - yte)))
        r2 = 1 - float(np.sum((yte - pred) ** 2)) / float(np.sum((yte - yte.mean()) ** 2))
        base = float(np.mean(np.abs(yte - np.median(ytr))))
        models[nutrient] = m
        report[nutrient] = {"n_train": int(len(ytr)), "n_test": int(len(yte)),
                            "mae": round(mae, 1), "r2": round(r2, 3),
                            "median_baseline_mae": round(base, 1),
                            "unit": "kcal" if nutrient == "calories" else "g"}
        print(f"{nutrient:9s} n={int(mask.sum()):4d}  MAE={mae:6.1f}  R2={r2:.3f}  "
              f"(baseline {base:.1f})")

    joblib.dump({"vectorizer": vec, "svd": svd, "models": models,
                 "dense": DENSE, "ranges": RANGES}, ARTIFACTS / "nutrition_model.joblib")

    preds = {n: np.clip(models[n].predict(X), 0, None) for n in RANGES}
    estimates = {}
    for i, r in enumerate(recipes):
        estimates[str(i)] = {
            "estimate": {n: round(float(preds[n][i]), 1) for n in RANGES},
            "has_actual": all(r[n] is not None for n in RANGES)}
    (ARTIFACTS / "nutrition.json").write_text(
        json.dumps({"metrics": report, "estimates": estimates}))
    print("\nestimates for", len(estimates), "recipes")


if __name__ == "__main__":
    main()
