from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["recipes"] > 1000


def test_metrics_reports_nutrition():
    body = client.get("/metrics").json()
    assert "calories" in body["nutrition"]
    assert body["nutrition"]["calories"]["mae"] > 0


def test_browse_and_detail():
    listing = client.get("/recipes", params={"limit": 5}).json()
    assert listing["total"] > 0
    assert len(listing["items"]) == 5
    assert "directions" not in listing["items"][0]  # cards stay compact

    rid = listing["items"][0]["id"]
    detail = client.get(f"/recipes/{rid}").json()
    assert detail["id"] == rid
    assert detail["directions"]
    assert "similar" in detail


def test_text_search_ranks_query():
    body = client.get("/recipes", params={"q": "chicken", "limit": 8}).json()
    assert body["items"]
    titles = " ".join(i["title"].lower() for i in body["items"])
    assert "chicken" in titles


def test_recipe_not_found():
    assert client.get("/recipes/999999").status_code == 404


def test_ingredient_search():
    r = client.post("/search/ingredients",
                    json={"have": ["chicken", "tomato", "basil"], "limit": 5})
    assert r.status_code == 200
    items = r.json()["items"]
    assert items
    assert 0 <= items[0]["coverage"] <= 1
    assert "missing" in items[0]


def test_ingredient_search_excludes():
    r = client.post("/search/ingredients",
                    json={"have": ["chicken"], "exclude": ["chicken"], "limit": 5})
    for item in r.json()["items"]:
        assert "chicken" not in item["recipe"]["key_ingredients"]


def test_recommend_free_text():
    body = client.post("/recommend", json={"text": "spicy noodle soup", "limit": 5}).json()
    assert len(body["items"]) == 5
    assert all("score" in i for i in body["items"])


def test_nutrition_estimate():
    body = client.post("/nutrition",
                       json={"ingredients": ["2 cups flour", "1 cup butter", "3 eggs"]}).json()
    est = body["estimate"]
    assert est["calories"] > 0 and est["protein"] >= 0 and est["fat"] >= 0


def test_assistant_local_backend_is_grounded():
    body = client.post("/assistant", json={"message": "What can I make with chickpeas?"}).json()
    assert body["backend"] in {"local", "gemini"}
    assert body["reply"]
    assert body["grounded_on"]


def test_assistant_guardrail_off_topic():
    body = client.post("/assistant", json={"message": "What is the bitcoin price today?"}).json()
    assert body["backend"] == "guardrail"


def test_validation_rejects_empty_recommend():
    assert client.post("/recommend", json={"text": ""}).status_code == 422
