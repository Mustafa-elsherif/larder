"""In-memory data and model store.

Loads the serialized artifacts once at process start and serves every query from
memory: text and ingredient search, recipe lookup, similarity, free-text
recommendation, and nutrition estimation. Nothing is trained at request time.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
from sklearn.preprocessing import normalize

from . import config

# Common pantry items most kitchens already stock. For ingredient-based search we
# treat these as available so a recipe is not penalised for needing salt or water.
PANTRY_STAPLES = {
    "salt", "pepper", "water", "oil", "olive", "butter", "sugar", "flour",
    "garlic", "onion", "onions", "vegetable", "kosher", "black", "white",
}

TOKEN = re.compile(r"[a-z]+")


def _tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


class Store:
    def __init__(self, artifacts: Path, data: Path):
        self.recipes: list[dict] = json.loads((data / "recipes.json").read_text(encoding="utf-8"))
        self.vocab: list[str] = json.loads((data / "ingredient_vocab.json").read_text(encoding="utf-8"))
        self.similar: dict = json.loads((artifacts / "similar.json").read_text(encoding="utf-8"))
        nut = json.loads((artifacts / "nutrition.json").read_text(encoding="utf-8"))
        self.nutrition_metrics: dict = nut["metrics"]
        self.nutrition_estimates: dict = nut["estimates"]

        rec = joblib.load(artifacts / "recommender.joblib")
        self.vectorizer = rec["vectorizer"]
        self.svd = rec["svd"]
        self.emb: np.ndarray = rec["emb"]

        nm = joblib.load(artifacts / "nutrition_model.joblib")
        self.n_vectorizer = nm["vectorizer"]
        self.n_svd = nm["svd"]
        self.n_models = nm["models"]
        self.n_dense = nm["dense"]
        self.n_ranges = nm["ranges"]

        # Precompute a lowercase search blob per recipe for fast text matching.
        self._blobs = [
            (r["title"].lower(), set(r["ing_keys"]), " ".join(r.get("categories", [])).lower())
            for r in self.recipes
        ]

    # ----- serialization helpers -------------------------------------------------
    def card(self, r: dict) -> dict:
        """Compact form for lists: no full directions."""
        est = self.nutrition_estimates.get(str(r["id"]), {})
        return {
            "id": r["id"],
            "title": r["title"],
            "categories": r.get("categories", []),
            "ingredient_count": len(r["ingredients"]),
            "key_ingredients": r["ing_keys"][:8],
            "rating": r.get("rating"),
            "nutrition": self._nutrition_view(r, est),
        }

    def detail(self, r: dict) -> dict:
        est = self.nutrition_estimates.get(str(r["id"]), {})
        return {
            "id": r["id"],
            "title": r["title"],
            "ingredients": r["ingredients"],
            "directions": r["directions"],
            "categories": r.get("categories", []),
            "key_ingredients": r["ing_keys"],
            "rating": r.get("rating"),
            "nutrition": self._nutrition_view(r, est),
        }

    def _nutrition_view(self, r: dict, est: dict) -> dict:
        has_actual = all(r.get(k) is not None for k in ("calories", "protein", "fat"))
        if has_actual:
            return {
                "source": "dataset",
                "calories": r["calories"],
                "protein": r["protein"],
                "fat": r["fat"],
            }
        e = est.get("estimate", {})
        return {
            "source": "estimated",
            "calories": e.get("calories"),
            "protein": e.get("protein"),
            "fat": e.get("fat"),
        }

    # ----- queries ----------------------------------------------------------------
    def get(self, rid: int) -> dict | None:
        if 0 <= rid < len(self.recipes) and self.recipes[rid]["id"] == rid:
            return self.recipes[rid]
        return next((r for r in self.recipes if r["id"] == rid), None)

    def search(self, query: str, limit: int, offset: int) -> tuple[list[dict], int]:
        q = (query or "").strip().lower()
        if not q:
            ranked = self.recipes
        else:
            terms = set(_tokens(q))
            scored = []
            for r, (title, ings, cats) in zip(self.recipes, self._blobs):
                score = 0.0
                for t in terms:
                    if t in title:
                        score += 3.0
                    if t in ings:
                        score += 2.0
                    if t in cats:
                        score += 1.0
                if q in title:
                    score += 4.0
                if score:
                    scored.append((score, r.get("rating") or 0, r))
            scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
            ranked = [r for _, _, r in scored]
        total = len(ranked)
        page = ranked[offset: offset + limit]
        return [self.card(r) for r in page], total

    def by_ingredients(self, have: list[str], exclude: list[str], limit: int) -> list[dict]:
        have_set = {t for item in have for t in _tokens(item)}
        exclude_set = {t for item in exclude for t in _tokens(item)}
        available = have_set | PANTRY_STAPLES
        results = []
        for r in self.recipes:
            keys = set(r["ing_keys"])
            if keys & exclude_set:
                continue
            required = keys - PANTRY_STAPLES
            if not required:
                continue
            missing = sorted(required - available)
            matched = sorted((keys & have_set) - PANTRY_STAPLES)
            if not matched:
                continue
            coverage = (len(required) - len(missing)) / len(required)
            results.append({
                "coverage": round(coverage, 3),
                "missing": missing,
                "matched": matched,
                "recipe": self.card(r),
            })
        results.sort(key=lambda x: (x["coverage"], -len(x["missing"])), reverse=True)
        return results[:limit]

    def similar_to(self, rid: int, limit: int) -> list[dict]:
        out = []
        for s in self.similar.get(str(rid), [])[:limit]:
            r = self.get(s["id"])
            if r:
                out.append({"score": s["score"], "recipe": self.card(r)})
        return out

    def recommend(self, text: str, limit: int) -> list[dict]:
        text = (text or "").strip()
        if not text:
            return []
        vec = self.vectorizer.transform([text.lower()])
        emb = normalize(self.svd.transform(vec))
        sims = (self.emb @ emb.T).ravel()
        idx = np.argsort(sims)[::-1][:limit]
        return [
            {"score": round(float(sims[i]), 3), "recipe": self.card(self.recipes[int(i)])}
            for i in idx
        ]

    def estimate_nutrition(self, ingredients: list[str]) -> dict:
        text = " ".join(ingredients).lower()
        vec = self.n_vectorizer.transform([text])
        xs = self.n_svd.transform(vec)
        eng = [[float(len(ingredients)), float(len(text))]
               + [float(text.count(k)) for k in self.n_dense]]
        x = np.hstack([xs, np.array(eng)])
        out = {}
        for name, model in self.n_models.items():
            val = float(np.clip(model.predict(x), 0, None)[0])
            out[name] = round(val, 1)
        return out


@lru_cache(maxsize=1)
def get_store() -> Store:
    return Store(config.ARTIFACTS, config.DATA)
