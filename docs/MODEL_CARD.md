# Model card: Larder

Larder ships three small models plus a retrieval-grounded assistant. This card covers
what they are, how they were trained and evaluated, and where they should not be trusted.

## Overview

| Component | Type | Input | Output |
| --- | --- | --- | --- |
| Recommender | TF-IDF + truncated SVD (64 dims), cosine similarity | recipe text or a free-text query | ranked similar recipes |
| Nutrition estimator | Ridge regression per nutrient, on TF-IDF + SVD + engineered features | ingredient lines | calories, protein, fat per serving |
| Ingredient search | Set-coverage ranking over normalized key ingredients | ingredients you have / exclude | recipes ranked by coverage |
| Assistant | Retrieval-augmented generation, Gemini with a local fallback | a cooking question in any language | a grounded reply in the same language |

## Data

- **Source.** The public Epicurious recipe collection (titles, ingredient lines, directions,
  category tags, per-serving nutrition).
- **Cleaning.** `ml/prepare_dataset.py` drops malformed entries, deduplicates by title,
  derives normalized key ingredients by document-frequency filtering, and keeps a fixed
  2,600-recipe subset with a fixed seed.
- **Nutrition labels.** Present for roughly a quarter of recipes in the source; the estimator
  is trained only on recipes with values inside plausible ranges.

## Training and evaluation

Models are trained once by the `ml/` scripts and serialized to `backend/artifacts/`. Metrics
are measured on a held-out 20% split, never tuned on the test data.

**Nutrition estimator** (held-out MAE, lower is better):

| Nutrient | MAE | Median-baseline MAE | R² |
| --- | --- | --- | --- |
| Calories (kcal) | 223.6 | 255.9 | 0.243 |
| Protein (g) | 12.3 | 14.1 | 0.281 |
| Fat (g) | 15.6 | 17.3 | 0.167 |

Trained in log space because nutrition is right-skewed. It beats a median-guess baseline on
every nutrient.

**Recommender.** Evaluated by category overlap of neighbours: the top-5 nearest recipes
share category tags 6.0x more often than random pairs (0.233 vs 0.039 mean Jaccard overlap).
The 64-dimension embedding sits at the knee of the explained-variance curve.

## Intended use

Helping home cooks discover recipes, plan around what they have, and get quick cooking
guidance. It is a discovery and inspiration tool.

## Limitations and risks

- **Nutrition is an estimate, not a label.** It is derived from ingredient text without exact
  quantities and carries real error (see MAE above). The interface always marks estimated
  values. Do not use it for medical, clinical or precise dietary decisions.
- **Allergies and diet.** The assistant is not a safety authority. It reminds users to check
  ingredient labels and consult a professional, and it can still be wrong. Always verify.
- **Dataset scope.** The collection skews toward Western and Epicurious-style recipes, so
  coverage of other cuisines is uneven, and recommendations reflect that bias.
- **Assistant grounding.** Replies are grounded in retrieved recipes and general cooking
  knowledge. With Gemini it can still produce fluent errors; without a key the local fallback
  is limited to summarizing retrieved recipes.
- **Language.** Language detection and reply are handled by the model. The local fallback
  answers from recipe text and does not translate.

## Privacy

No user accounts, no tracking, no personal data stored. The Gemini key is read from the
server environment and never exposed to the browser or written to logs.
