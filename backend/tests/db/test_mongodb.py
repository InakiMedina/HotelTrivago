import os
from uuid import uuid4

from pymongo import MongoClient


def test_authenticated_mongodb_round_trip():
    client = MongoClient(
        host=os.environ["MONGO_HOST"],
        port=int(os.environ["MONGO_PORT"]),
        username=os.environ["MONGO_USERNAME"],
        password=os.environ["MONGO_PASSWORD"],
        authSource=os.environ["MONGO_AUTH_SOURCE"],
        serverSelectionTimeoutMS=5000,
    )
    database = client[os.environ["MONGO_DB"]]
    collection_name = f"ci_round_trip_{uuid4().hex}"
    collection = database[collection_name]

    try:
        result = collection.insert_one({"purpose": "ci", "value": 80})

        assert result.acknowledged
        assert collection.find_one({"_id": result.inserted_id}) == {
            "_id": result.inserted_id,
            "purpose": "ci",
            "value": 80,
        }
    finally:
        collection.drop()
        client.close()
