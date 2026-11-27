"""Larder API: FastAPI service exposing the recipe models over REST.

Artifacts load once at startup; every endpoint serves from memory.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from . import assistant, config
from .schemas import AssistantRequest, IngredientSearch, NutritionRequest, RecommendRequest
from .store import get_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_store()  # load and cache artifacts before serving traffic
    yield


app = FastAPI(
    title="Larder API",
    version=config.APP_VERSION,
    description="Recipe discovery, ingredient search, recommendations, nutrition "
                "estimation and a grounded cooking assistant.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
def health() -> dict:
    store = get_store()
    return {
        "status": "ok",
        "version": config.APP_VERSION,
        "recipes": len(store.recipes),
        "assistant_backend": "gemini" if config.GEMINI_API_KEY else "local",
    }


@app.get("/metrics", tags=["meta"])
def metrics() -> dict:
    return {"nutrition": get_store().nutrition_metrics}


@app.get("/ingredients", tags=["search"])
def ingredients() -> dict:
    return {"ingredients": get_store().vocab}


@app.get("/recipes", tags=["recipes"])
def list_recipes(
    q: str = Query("", max_length=200),
    limit: int = Query(24, ge=1, le=60),
    offset: int = Query(0, ge=0),
) -> dict:
    items, total = get_store().search(q, limit, offset)
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@app.get("/recipes/{recipe_id}", tags=["recipes"])
def get_recipe(recipe_id: int) -> dict:
    store = get_store()
    r = store.get(recipe_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Recipe not found")
    data = store.detail(r)
    data["similar"] = store.similar_to(recipe_id, 6)
    return data


@app.get("/recipes/{recipe_id}/similar", tags=["recommend"])
def similar(recipe_id: int, limit: int = Query(6, ge=1, le=24)) -> dict:
    store = get_store()
    if store.get(recipe_id) is None:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return {"items": store.similar_to(recipe_id, limit)}


@app.post("/search/ingredients", tags=["search"])
def search_ingredients(body: IngredientSearch) -> dict:
    items = get_store().by_ingredients(body.have, body.exclude, body.limit)
    return {"count": len(items), "items": items}


@app.post("/recommend", tags=["recommend"])
def recommend(body: RecommendRequest) -> dict:
    return {"items": get_store().recommend(body.text, body.limit)}


@app.post("/nutrition", tags=["nutrition"])
def nutrition(body: NutritionRequest) -> dict:
    return {
        "estimate": get_store().estimate_nutrition(body.ingredients),
        "note": "Per-serving estimate from ingredient text. Treat as a guide, not a label.",
    }


@app.post("/assistant", tags=["assistant"])
def ask_assistant(body: AssistantRequest) -> dict:
    return assistant.answer(get_store(), body.message)
