"""Bundle the precomputed data the static frontend needs to run with no backend.

Writes to frontend/data/:
  recipes.json  - every recipe with ingredients, directions, key ingredients and a
                  resolved nutrition block (dataset value where present, else the
                  model estimate);
  similar.json  - precomputed nearest neighbours per recipe (from the recommender);
  vocab.json    - the ingredient autocomplete vocabulary;
  metrics.json  - the honest held-out nutrition metrics, shown in the About panel.

Run after the ml/ training scripts:  python ml/build_frontend_data.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ARTIFACTS = ROOT / "backend" / "artifacts"
OUT = ROOT / "frontend" / "data"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    recipes = json.loads((DATA / "recipes.json").read_text(encoding="utf-8"))
    nut = json.loads((ARTIFACTS / "nutrition.json").read_text(encoding="utf-8"))
    estimates = nut["estimates"]

    compact = []
    for r in recipes:
        rid = str(r["id"])
        has_actual = all(r.get(k) is not None for k in ("calories", "protein", "fat"))
        if has_actual:
            nutrition = {"source": "dataset", "calories": r["calories"],
                         "protein": r["protein"], "fat": r["fat"]}
        else:
            e = estimates.get(rid, {}).get("estimate", {})
            nutrition = {"source": "estimated", "calories": e.get("calories"),
                         "protein": e.get("protein"), "fat": e.get("fat")}
        compact.append({
            "id": r["id"],
            "title": r["title"],
            "ingredients": r["ingredients"],
            "directions": r["directions"],
            "categories": r.get("categories", []),
            "ing_keys": r["ing_keys"],
            "rating": r.get("rating"),
            "nutrition": nutrition,
        })

    (OUT / "recipes.json").write_text(json.dumps(compact, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "similar.json").write_bytes((ARTIFACTS / "similar.json").read_bytes())
    (OUT / "vocab.json").write_bytes((DATA / "ingredient_vocab.json").read_bytes())
    (OUT / "metrics.json").write_text(json.dumps(nut["metrics"], indent=2), encoding="utf-8")

    total = sum((OUT / f).stat().st_size for f in ("recipes.json", "similar.json", "vocab.json"))
    print(f"wrote {len(compact)} recipes to {OUT}  ({total/1e6:.2f} MB bundle)")


if __name__ == "__main__":
    main()
