# Deployment

Larder has two deployable pieces: a static frontend and a containerized API.

## Frontend (GitHub Pages)

The frontend is served from `frontend/` and deploys automatically.

1. In the repository, open **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Push to `main`. The workflow in `.github/workflows/pages.yml` uploads `frontend/` and
   publishes it. The live URL appears in the Actions run and on the Pages settings page,
   as `https://<owner>.github.io/<repo>/`.

The site is self-contained: all paths are relative and the data bundle lives in
`frontend/data/`, so it works under a project subpath with no configuration. The cooking
assistant runs locally in the browser. To use the Gemini-backed API instead, set
`window.LARDER_API` in `frontend/index.html` to your deployed API URL.

## Backend API (container)

The API is a standard container. Build from the repository root so the dataset is in context:

```bash
docker build -f backend/Dockerfile -t larder-api .
docker run -p 8000:8000 -e GEMINI_API_KEY=your_key larder-api
```

Then open `http://127.0.0.1:8000/health` and `http://127.0.0.1:8000/docs`.

Environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | enables the Gemini assistant; empty uses the local fallback |
| `GEMINI_MODEL` | `gemini-2.0-flash` | model name for the assistant |
| `LARDER_ALLOWED_ORIGINS` | `*` | comma-separated CORS origins; set to your Pages URL in production |

Never bake the key into the image or commit it. Pass it at runtime.

### One hosted option: Google Cloud Run

Cloud Run serves the container directly and manages TLS and scaling. Store the key once as
a secret, build and push the image, then deploy it:

```bash
# one-time: store the key as a secret
printf '%s' "YOUR_KEY" | gcloud secrets create larder-gemini --data-file=-

# build the image (backend/Dockerfile, repo root as context) and push it
docker build -f backend/Dockerfile -t gcr.io/PROJECT_ID/larder-api .
docker push gcr.io/PROJECT_ID/larder-api

# deploy
gcloud run deploy larder-api \
  --image gcr.io/PROJECT_ID/larder-api \
  --region europe-west1 \
  --allow-unauthenticated \
  --set-env-vars GEMINI_MODEL=gemini-2.0-flash \
  --set-secrets GEMINI_API_KEY=larder-gemini:latest
```

After deploy, set `LARDER_ALLOWED_ORIGINS` to your Pages URL and put the service URL into
`window.LARDER_API` in the frontend.

Any other container host (Render, Fly.io, Railway, a VM with Docker) works the same way:
build the image, set the environment variables, expose port 8000.
