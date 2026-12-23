import os
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, OperationFailure


class Server(BaseModel):
    name: str
    id: str
    language: str
    framework: str


_client = None

DUPLICATE_ID_LIMIT = 20


def duplicate_ids(collection, limit=DUPLICATE_ID_LIMIT):
    """The ids stored more than once, most repeated first."""
    pipeline = [{"$group": {"_id": "$id", "count": {"$sum": 1}}},
                {"$match": {"count": {"$gt": 1}}},
                {"$sort": {"count": -1, "_id": 1}},
                {"$limit": limit}]
    return [doc["_id"] for doc in collection.aggregate(pipeline)]


def ensure_id_index(collection):
    """Build the unique index on id, naming the duplicates if the database already has them.

    The index is what keeps two concurrent creates from storing the same id twice, so it has
    to exist before the first request is served. A database that already holds duplicate ids
    cannot take it; that is a state an operator has to fix, and it should stop the app with
    the ids in the message rather than surface as a 500 on whichever request came first.
    """
    try:
        collection.create_index("id", unique=True)
    except OperationFailure as exc:
        # Only a duplicate key means the data is the problem. Anything else - an
        # unauthenticated user, a read-only server - is a different failure, and
        # telling an operator to delete documents would send them after nothing.
        if exc.code != 11000:
            raise
        ids = duplicate_ids(collection)
        named = ", ".join(repr(i) for i in ids) if ids else "the server did not name them"
        raise RuntimeError(
            "the servers collection already holds duplicate ids, so the unique index on id "
            f"cannot be built: {named}. Delete or merge those documents, then start again."
        ) from exc


def get_collection():
    """Return the servers collection, connecting on first use.

    Importing this module does not open a connection, so the tests and any tool
    can import it without a MongoDB running. The first call builds the unique id
    index, and the app calls it at startup, before any request is served.
    """
    global _client
    if _client is None:
        client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017/"))
        collection = client["server_db"]["servers"]
        # The global is assigned only after the index exists: if this raises, the next
        # call builds the index again rather than serving from a client that never had it.
        ensure_id_index(collection)
        _client = client
        return collection
    return _client["server_db"]["servers"]


@asynccontextmanager
async def lifespan(app):
    """Build the index before the first request, so a bad database stops the app here."""
    get_collection()
    yield


app = FastAPI(lifespan=lifespan)


# Create a server
@app.post("/servers/", response_model=Server)
def create_server(server: Server):
    try:
        get_collection().insert_one(server.model_dump())
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="A server with that id already exists")
    return server


# Get all servers, or the one with the given id as a one-element list
@app.get("/servers/", response_model=List[Server])
def get_servers(id: str = None):
    collection = get_collection()
    if id:
        document = collection.find_one({"id": id})
        if not document:
            raise HTTPException(status_code=404, detail="Server not found")
        return [Server(**document)]
    return [Server(**document) for document in collection.find()]


# Replace a server by id
@app.put("/servers/{id}", response_model=Server)
def update_server(id: str, updated_server: Server):
    if updated_server.id != id:
        raise HTTPException(status_code=422,
                            detail="The id in the body must match the id in the path")
    result = get_collection().replace_one({"id": id}, updated_server.model_dump())
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Server not found")
    return updated_server


# Delete a server by id
@app.delete("/servers/{id}", response_model=Server)
def delete_server(id: str):
    collection = get_collection()
    document = collection.find_one({"id": id})
    if not document:
        raise HTTPException(status_code=404, detail="Server not found")
    collection.delete_one({"id": id})
    return Server(**document)


@app.get("/servers/search/", response_model=List[Server])
def find_servers_by_name(name: str):
    documents = list(get_collection().find({"name": {"$regex": name, "$options": "i"}}))
    if not documents:
        raise HTTPException(status_code=404, detail="No servers found")
    return [Server(**document) for document in documents]


# Run the FastAPI application
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
