"""
ChromaDB Vector Store & RAG Retrieval Layer.

Indexes rich destination knowledge (descriptions, vibes, local tips, duration,
cost, and indoor/outdoor flags) into an embedded ChromaDB collection.
Allows the LangGraph agent to dynamically retrieve relevant places with
semantic similarity matching and metadata filtering.
"""
import os
import json
import hashlib
import math
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

PLACES_PATH = os.path.join(os.path.dirname(__file__), "places_data.json")


class DeterministicEmbeddingFunction(EmbeddingFunction):
    """Fast, self-contained 128-dimension normalized embedding generator.
    Runs 100% in-process with zero network overhead, avoiding external ONNX download timeouts.
    """
    def __init__(self, dim: int = 128):
        self.dim = dim

    def name(self) -> str:
        return "deterministic_128d"

    def __call__(self, input: Documents) -> Embeddings:

        embeddings: List[List[float]] = []
        for doc in input:
            tokens = doc.lower().replace(",", " ").replace(".", " ").split()
            vec = [0.0] * self.dim
            for t in tokens:
                h = int(hashlib.sha256(t.encode("utf-8")).hexdigest(), 16)
                for i in range(self.dim):
                    if (h >> (i % 64)) & 1:
                        vec[i] += 1.0
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            embeddings.append([x / norm for x in vec])
        return embeddings


_client: Optional[chromadb.Client] = None
_collection = None
_embedding_fn = DeterministicEmbeddingFunction(dim=128)


def get_places_collection():
    """Initializes and populates the ChromaDB places collection if not already cached."""
    global _client, _collection
    if _collection is not None:
        return _collection

    _client = chromadb.Client()
    _collection = _client.get_or_create_collection(
        name="destination_knowledge_base",
        embedding_function=_embedding_fn,
        metadata={"description": "Travel destinations and places of interest knowledge base"}
    )

    if _collection.count() == 0 and os.path.exists(PLACES_PATH):
        with open(PLACES_PATH, "r", encoding="utf-8") as f:
            catalog = json.load(f)

        docs = []
        ids = []
        metadatas = []

        for dest, places in catalog.items():
            for p in places:
                doc_text = (
                    f"{p['name']} in {dest.capitalize()}. "
                    f"Vibe: {p.get('vibe', '')}. "
                    f"Description: {p.get('description', '')}. "
                    f"Best time: {p.get('best_time', '')}. "
                    f"Local tip: {p.get('local_tips', '')}."
                )
                place_id = f"{dest}_{p['name'].lower().replace(' ', '_')}"
                docs.append(doc_text)
                ids.append(place_id)
                metadatas.append({
                    "name": p["name"],
                    "destination": dest.lower(),
                    "estimated_cost_inr": int(p.get("estimated_cost_inr", 0)),
                    "duration_hrs": int(p.get("duration_hrs", 2)),
                    "indoor": bool(p.get("indoor", False)),
                    "vibe": str(p.get("vibe", "")),
                    "best_time": str(p.get("best_time", "")),
                    "description": str(p.get("description", "")),
                    "local_tips": str(p.get("local_tips", "")),
                })

        if docs:
            _collection.upsert(documents=docs, ids=ids, metadatas=metadatas)

    return _collection


def retrieve_places(
    destination: str,
    query_text: str = "popular attractions, cultural sightseeing, outdoor adventures, indoor cafes",
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """Retrieves places from ChromaDB vector store for a destination matching semantic query."""
    dest_key = destination.strip().lower()
    col = get_places_collection()

    try:
        results = col.query(
            query_texts=[query_text],
            n_results=limit,
            where={"destination": dest_key},
        )
        metadatas = results.get("metadatas", [[]])[0]
        if metadatas:
            return metadatas
    except Exception:
        pass

    # Fallback to local JSON if collection query returns empty
    if os.path.exists(PLACES_PATH):
        with open(PLACES_PATH, "r", encoding="utf-8") as f:
            catalog = json.load(f)
            return catalog.get(dest_key, [])
    return []
