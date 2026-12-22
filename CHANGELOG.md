# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Tests for every endpoint, using mongomock so they need no database, run by
  CI on pushes to `main` and on pull requests.
- Contributor guide, issue template, pull request template and this changelog.
- Weekly dependency update pull requests for pip and GitHub Actions.
- `MONGO_URI` is read from the environment, which is what the Dockerfile and
  the Kubernetes manifests already set.

### Fixed

- `GET /servers/` failed on pydantic 2 because the documents were passed to the
  model positionally. They are now passed as keyword arguments.
- `POST /servers/` stored the client's `id` but returned the Mongo document id,
  so a server created through the API could not be fetched by the id it
  returned. It now stores and returns the same `id`, and rejects a duplicate
  with 409.
- `requirements.txt` listed `typing`, a Python 3.4 backport that is not needed
  and shadows nothing useful on 3.10, and pinned nothing.

### Changed

- `server.dict()` replaced with `server.model_dump()` for pydantic 2.
