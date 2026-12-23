# RESTAPI_FASTAPI

A small CRUD API for a server inventory, built with FastAPI and stored in
MongoDB, with a Streamlit page in front of it and a Dockerfile plus Kubernetes
manifests for running it. It is a demo of the whole path from endpoint to
container, not a production service.

## Requirements

- Python 3.11
- MongoDB, either local or reachable through `MONGO_URI`

## Setup

```bash
pip install -r requirements.txt
uvicorn app:app --reload
```

The API reads `MONGO_URI` and falls back to `mongodb://localhost:27017/`. With
MongoDB running locally, that fallback is enough.

The unique index on `id` is built at startup, before the first request is served.
If the database already holds the same `id` twice, the index cannot be built and
the app stops there, naming the duplicate ids: delete or merge those documents and
start it again. A database created by this app never gets into that state; one that
predates the index can.

The Streamlit page expects the API on `http://127.0.0.1:8000`:

```bash
streamlit run streamlit_app.py
```

## Endpoints

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/servers/` | Create a server. Returns 409 if the `id` already exists; a unique index enforces that, not just a check. |
| `GET` | `/servers/` | List every server. |
| `GET` | `/servers/?id=<id>` | Return that server as a one-element list, or 404. |
| `PUT` | `/servers/{id}` | Replace a server. The body `id` must match the path, otherwise 422; 404 when the id does not exist. |
| `DELETE` | `/servers/{id}` | Delete a server and return it, or 404. |
| `GET` | `/servers/search/?name=<text>` | Case-insensitive name search, or 404 when nothing matches. |

A server is `{"id": str, "name": str, "language": str, "framework": str}`.

Interactive docs are at `/docs` once the app is running.

## Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

The tests use mongomock and the app connects to MongoDB only on first use, so
the suite needs no database and no external network. CI runs the same command on
Python 3.11 for pushes to `main` and for pull requests.

## Docker and Kubernetes

- `Dockerfile` builds an image on `python:3.11-slim` (fastapi, pydantic and
  uvicorn all need 3.11 or newer) that runs `uvicorn app:app` on port 80.
- `deployment.yaml` and `service.yaml` run that image with `MONGO_URI` set to a
  Mongo service in the same cluster. The image name in the manifest is a
  placeholder and has to be replaced with a real one.

Neither the image build nor a cluster deployment was run here, so treat those
two as untested starting points.

## Limits

- No authentication and no input limits. Do not expose it publicly.
- `id` is supplied by the caller; the service does not generate one.
- There is no pagination on `GET /servers/`.

## License

MIT. See `LICENSE`.
