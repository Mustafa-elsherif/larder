<div align="center">

<img src="docs/logo.svg" alt="Larder" width="300" />

**Cook with what you already have.**

Larder is an AI-powered recipe discovery platform. It searches recipes by the
ingredients in your kitchen, recommends dishes similar to the ones you like,
estimates nutrition where the source data has none, and answers cooking questions
in any language through a grounded assistant.

### [Open the live site →](https://mustafa-elsherif.github.io/larder/)

The demo runs entirely in your browser from a precomputed data bundle, so it works
with no backend.

</div>

---

![Larder home page](docs/screenshots/home-light.png)

## What it does

- **Ingredient search.** List what you have; Larder ranks recipes by how much of each
  you can already make and shows the few things you still need.
- **Recommendations.** A latent-semantic embedding of every recipe powers both "recipes
  like this one" and free-text search for a craving.
- **Nutrition estimates.** A regression model fills calories, protein and fat for recipes
  with no published nutrition, and the app always marks whether a figure is from the
  dataset or the model.
- **Cooking assistant.** A retrieval-grounded assistant that detects your language and
  replies in it, backed by Gemini on the server with a local fallback so it always works.
  There is no API-key field in the interface; the key lives on the server only.

## A look around

**Pantry search** ranks recipes by how much of each you can already make, and names the
few things you still need.

![Pantry search with coverage ranking](docs/screenshots/pantry-light.png)

**Every recipe** gets numbered steps, an ingredient panel, and nutrition marked as either
from the dataset or a model estimate.

![Recipe detail page](docs/screenshots/recipe-light.png)

**The cooking assistant** answers in the language you ask in and grounds its replies in real
recipes. It works in light and dark themes.

![Cooking assistant in dark mode](docs/screenshots/assistant-dark.png)

The site is live at **https://mustafa-elsherif.github.io/larder/** and deploys from
`frontend/` on every push to `main` (see `.github/workflows/pages.yml`). It runs entirely in
the browser from a precomputed data bundle, so it needs no backend.

## Architecture

![How it works. Your kitchen: Ingredients as you would write them. Match: How much of each recipe is already there. Meaning: Recipes placed near each other by what they are about. Nutrition: Estimated where the source had none, and marked as such. Dinner: The few things still to buy, and the steps.](docs/diagrams/how-it-works.webp)

```
            data/recipes.json  (2,600 cleaned recipes)
                      |
        ml/ training scripts  ->  backend/artifacts/*.joblib, *.json
                      |
        +-------------+--------------------------------+
        |                                              |
  frontend/ (static)                           backend/ (FastAPI)
  browser-side search,                         validated REST API,
  recommendations, nutrition,                  same models + Gemini
  local assistant                              assistant, Dockerized
```

A fuller diagram and the reasoning behind each model choice are in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and the notebooks.

## Models and results

All models are small, trained once, and serialized to `backend/artifacts/`. Inference is
instant; the user never waits for training. Metrics are measured on a held-out 20% split
and reported honestly.

**Nutrition estimation** (ridge regression on ingredient text, lower MAE is better):

![Nutrition: a modest gain over the median. How much smaller the mean absolute error is than always guessing the median. The estimates stay rough, and the page marks them.](docs/diagrams/results.webp)

| Nutrient | MAE | Median-baseline MAE | R² |
| --- | --- | --- | --- |
| Calories (kcal) | 223.6 | 255.9 | 0.243 |
| Protein (g) | 12.3 | 14.1 | 0.281 |
| Fat (g) | 15.6 | 17.3 | 0.167 |

The model beats a median-guess baseline on every nutrient. Estimating nutrition from
ingredient text without exact quantities is inherently noisy, so the modest R² is expected
and stated plainly.

**Recommender** (TF-IDF + truncated SVD, 64-dimension embedding): the top-5 nearest
neighbours of a recipe share category tags **6.0x** more often than random pairs
(0.233 vs 0.039 mean category overlap), confirming the embedding captures real structure.

See [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md) for intended use, data, and limitations.

## Repository layout

```
backend/      FastAPI service, serialized artifacts, tests, Dockerfile
frontend/     static site for GitHub Pages, with its precomputed data bundle
ml/           training and data-preparation scripts
data/         cleaned recipe dataset and ingredient vocabulary
notebooks/    executed analysis: data, modelling, evaluation
docs/         model card and architecture
```

## Run it locally

### Backend API

```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
# open http://127.0.0.1:8000/docs for the interactive API
```

Set `GEMINI_API_KEY` in the environment to enable the Gemini-backed assistant. Without it,
the `/assistant` endpoint uses the local grounded responder.

Run the tests:

```bash
python -m pytest backend/tests -q
```

### Frontend

```bash
cd frontend
python -m http.server 8000
# open http://127.0.0.1:8000
```

To point the assistant at a running API, set `window.LARDER_API` in `frontend/index.html`.

### Retrain the models (optional)

The trained artifacts and the cleaned dataset are committed, so this is not needed to run
the project. To regenerate from the raw source, see [`NEEDS.md`](NEEDS.md), then:

```bash
python ml/prepare_dataset.py path/to/full_format_recipes.json
python ml/train_recommender.py
python ml/train_nutrition.py
python ml/build_frontend_data.py
```

## API

The backend serves the models as a validated REST API. Interactive docs are at `/docs`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | status and which assistant backend is active |
| `GET` | `/recipes?q=&limit=&offset=` | browse and text-search recipes |
| `GET` | `/recipes/{id}` | full recipe with nutrition and similar recipes |
| `GET` | `/recipes/{id}/similar` | nearest recipes by embedding |
| `POST` | `/search/ingredients` | rank recipes by what you have and exclude |
| `POST` | `/recommend` | rank recipes against a free-text craving |
| `POST` | `/nutrition` | estimate calories, protein and fat for an ingredient list |
| `POST` | `/assistant` | grounded, multilingual cooking answer |

Examples:

```bash
# what can I cook with these?
curl -s http://127.0.0.1:8000/search/ingredients \
  -H "Content-Type: application/json" \
  -d '{"have": ["chicken", "lemon", "rice"], "limit": 5}'

# ask the assistant (replies in the language you ask in)
curl -s http://127.0.0.1:8000/assistant \
  -H "Content-Type: application/json" \
  -d '{"message": "Que puis-je cuisiner avec des pois chiches?"}'
```

## Deployment

The frontend ships to GitHub Pages automatically. The backend is containerized and
deploy-ready. Full steps, including one hosted backend option, are in
[`DEPLOYMENT.md`](DEPLOYMENT.md).

## Data and safety

Larder is built on the public Epicurious recipe collection. Nutrition figures shown for
recipes without published values are model estimates, not nutrition labels. The assistant
is limited to cooking topics and reminds you to check ingredient labels for allergy
questions; it is not a source of medical or dietary advice.
