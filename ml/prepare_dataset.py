"""Clean and subset the Epicurious recipe dataset into data/recipes.json.

Source (public, no login): the Epicurious "full_format_recipes.json", 20,130
recipes with title, ingredients, directions, categories and per-serving
nutrition. We keep a clean, deduplicated subset and derive a normalized
ingredient keyword set per recipe for ingredient-based search.

Usage:
    python ml/prepare_dataset.py path/to/full_format_recipes.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = 2600
SEED = 13

UNITS = {
    "cup", "cups", "tablespoon", "tablespoons", "tbsp", "teaspoon", "teaspoons",
    "tsp", "pound", "pounds", "lb", "lbs", "ounce", "ounces", "oz", "gram",
    "grams", "kg", "ml", "liter", "liters", "quart", "quarts", "pint", "pints",
    "gallon", "pinch", "dash", "can", "cans", "package", "packages", "jar",
    "jars", "slice", "slices", "piece", "pieces", "clove", "cloves", "sprig",
    "sprigs", "stick", "sticks", "head", "heads", "bunch", "bunches", "handful",
    "inch", "inches", "cm", "quart", "stalk", "stalks", "box", "bottle",
}
STOP = {
    "fresh", "chopped", "minced", "diced", "sliced", "grated", "ground", "peeled",
    "seeded", "cooked", "uncooked", "large", "medium", "small", "finely",
    "coarsely", "thinly", "roughly", "halved", "quartered", "drained", "rinsed",
    "softened", "melted", "room", "temperature", "cut", "into", "about", "plus",
    "more", "taste", "optional", "divided", "such", "garnish", "serving", "served",
    "freshly", "very", "well", "and", "or", "of", "with", "for", "the", "a", "an",
    "in", "on", "to", "at", "least", "halves", "preferably", "trimmed", "thin",
    "thick", "pieces", "lengthwise", "crosswise", "plus", "total", "warm", "cold",
    "hot", "dry", "dried", "wet", "whole", "half", "ripe", "firm", "unsalted",
    "salted", "all", "purpose", "extra", "virgin", "light", "dark", "low",
    "reduced", "sodium", "free", "pure", "fine", "coarse", "grade", "store",
    "bought", "homemade", "prepared", "cup", "approximately", "each", "size",
    "pretrimmed", "cleaves", "leaf", "stemmed", "crushed", "crumbled", "shredded",
    "beaten", "packed", "level", "scant", "generous", "good", "quality", "nonstick",
    "cooking", "spray", "if", "desired", "needed", "additional", "note", "see",
    "container", "containers", "envelope", "envelopes", "bag", "bags", "sheet",
    "sheets", "carton", "cartons", "loaf", "loaves", "strip", "strips", "wedge",
    "wedges", "ball", "balls", "round", "rounds", "part", "parts", "batch",
    "recipe", "long", "wide", "deep", "square", "one", "two", "three", "four",
    "five", "six", "seven", "eight", "nine", "ten", "twelve", "dozen", "pound",
    "quart", "jar", "number", "ingredient", "ingredients", "containers", "cube",
    "cubes", "drop", "drops", "layer", "layers", "amount", "equipment", "from",
}


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z]+", text.lower())
    out = []
    for t in toks:
        if len(t) < 3 or t in UNITS or t in STOP:
            continue
        out.append(t)
    return out


def clean_cat(cats) -> list[str]:
    bad = {"bon appétit", "bon appã©tit", "gourmet", "kidney friendly", "peanut free",
           "soy free", "no sugar added", "tree nut free", "house & garden",
           "cookbooks", "self", "epi + ushg", "advance prep required"}
    out = []
    for c in cats or []:
        c = c.strip()
        if not c or c.lower() in bad or len(c) > 24:
            continue
        out.append(c)
    return out[:8]


def main() -> None:
    if len(sys.argv) < 2:
        print("Pass the path to full_format_recipes.json"); sys.exit(1)
    raw = json.load(open(sys.argv[1], encoding="utf-8"))

    # first pass: build ingredient vocabulary from document frequency
    doc_freq: Counter = Counter()
    valid = []
    seen = set()
    for r in raw:
        if not r:
            continue
        title = (r.get("title") or "").strip()
        ings = [i.strip() for i in (r.get("ingredients") or []) if i and i.strip()]
        dirs = [d.strip() for d in (r.get("directions") or []) if d and d.strip()]
        if not title or not (3 <= len(title) <= 110):
            continue
        if not (2 <= len(ings) <= 35) or not dirs:
            continue
        key = title.lower()
        if key in seen:
            continue
        seen.add(key)
        toks = set(tokenize(" ".join(ings)))
        doc_freq.update(toks)
        valid.append((r, title, ings, dirs, toks))

    # keywords that appear in at least 12 recipes are treated as real ingredients
    known = {t for t, c in doc_freq.items() if c >= 12}

    import random
    random.Random(SEED).shuffle(valid)

    recipes = []
    for r, title, ings, dirs, toks in valid:
        ing_keys = sorted(toks & known)
        if len(ing_keys) < 2:
            continue
        def num(x):
            try:
                v = float(x)
                return round(v, 1) if v == v and v >= 0 else None
            except (TypeError, ValueError):
                return None
        recipes.append({
            "id": len(recipes),
            "title": title,
            "ingredients": ings,
            "directions": dirs,
            "categories": clean_cat(r.get("categories")),
            "calories": num(r.get("calories")),
            "protein": num(r.get("protein")),
            "fat": num(r.get("fat")),
            "sodium": num(r.get("sodium")),
            "rating": num(r.get("rating")),
            "ing_keys": ing_keys,
        })
        if len(recipes) >= TARGET:
            break

    (ROOT / "data" / "recipes.json").write_text(
        json.dumps(recipes, ensure_ascii=False), encoding="utf-8")
    # ingredient vocabulary for the UI autocomplete
    vocab = Counter()
    for rc in recipes:
        vocab.update(rc["ing_keys"])
    top = [w for w, _ in vocab.most_common(250)]
    (ROOT / "data" / "ingredient_vocab.json").write_text(
        json.dumps(top, ensure_ascii=False), encoding="utf-8")

    n_nut = sum(1 for r in recipes if r["calories"] is not None)
    print(f"recipes: {len(recipes)}  known ingredient tokens: {len(known)}")
    print(f"with nutrition: {n_nut}  vocab top: {len(top)}")
    print("sample ing_keys:", recipes[0]["title"], "->", recipes[0]["ing_keys"][:8])


if __name__ == "__main__":
    main()
