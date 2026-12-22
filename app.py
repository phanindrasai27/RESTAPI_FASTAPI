import os
from typing import List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

app = FastAPI()


class Server(BaseModel):
    name: str
    id: str
    language: str
    framework: str


_client = None


def get_collection():
    """Return the servers collection, connecting on first use.

    Importing this module does not open a connection, so the tests and any tool
    can import it without a MongoDB running. The id index is unique, which is
    what keeps two concurrent creates from storing the same id twice.
    """
    global _client
    if _client is None:
        _client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017/"))
        collection = _client["server_db"]["servers"]
        collection.create_index("id", unique=True)
        return collection
    return _client["server_db"]["servers"]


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
