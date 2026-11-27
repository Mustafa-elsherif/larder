# Data provenance and access notes

## Dataset

Larder uses the public **Epicurious** recipe collection (`full_format_recipes.json`):
about 20,000 recipes with titles, ingredients, directions, categories and per-serving
nutrition.

- The **cleaned 2,600-recipe subset is committed** to this repository at
  `data/recipes.json`, along with the trained artifacts. Running the app, the API, the
  frontend and the notebooks needs **no download and no login**.
- To **regenerate from scratch**, you need the raw `full_format_recipes.json`. The common
  mirror of this file is on Kaggle, which requires a free account to download. Because the
  cleaned subset is already committed, this step is optional and only needed to rebuild the
  dataset from the original source.

No other data source requires authentication, and nothing is downloaded at runtime.

## Secrets

- `GEMINI_API_KEY` is optional and read from the server environment only. The project runs
  fully without it (the assistant uses a local grounded fallback). No key is committed, and
  there is no key field in the user interface.
