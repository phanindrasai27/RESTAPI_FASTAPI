# Contributing

A small FastAPI service that stores a "server inventory" in MongoDB, with a
Streamlit page in front of it. Bug reports and small, focused pull requests are
welcome.

## Getting set up

1. Fork the repository and clone your fork.
2. Install the dependencies:

   ```bash
   pip install -r requirements.txt -r requirements-dev.txt
   ```

3. Run the tests. They use an in-memory Mongo (mongomock), so no database is
   needed:

   ```bash
   python -m pytest -q
   ```

4. Run the API against a real MongoDB:

   ```bash
   uvicorn app:app --reload
   ```

   The API reads `MONGO_URI` and falls back to
   `mongodb://localhost:27017/`.

## What a pull request should contain

- One change, described in the pull request body: what it changes and why.
- A test in `tests/` for any change to an endpoint.
- The tests passing locally. CI runs the same command on Python 3.10.
- No new dependency unless the change needs it; say why in the pull request.

## Review

This is a personal project, so review happens when time allows. There is no
guaranteed turnaround.

## Scope

The service has no authentication. It is a demo of the API, the container and
the manifests, not something to put on the open internet.
