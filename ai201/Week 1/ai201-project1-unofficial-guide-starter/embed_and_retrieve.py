"""
Milestone 4 — Embedding + Retrieval
===================================

Implements stages 3, 4, and 5 of the pipeline in planning.md:

    3. Embedding     (all-MiniLM-L6-v2 via sentence-transformers)
    4. Vector Store  (ChromaDB, persisted to chroma_db/)
    5. Retrieval     (ChromaDB vector query, top-k = 3)

Reads the embedding-ready chunks produced by Milestone 3 (chunks.json),
embeds each chunk's text with all-MiniLM-L6-v2, stores the vectors +
documents + metadata in a persistent ChromaDB collection, and exposes a
`retrieve()` function that Milestone 5 (generation) calls to fetch context.

Design choices (from planning.md):
    - Embedding model: all-MiniLM-L6-v2  (planning.md > Retrieval Approach).
    - Top-k: 3  (enough context without overwhelming the LLM).
    - Embeddings are L2-normalized and the collection uses COSINE distance,
      which is the right similarity metric for MiniLM sentence embeddings.
    - Stage 3 (embed) and stage 4 (store) are kept explicit and separate,
      mirroring the architecture diagram: we compute vectors ourselves
      instead of letting Chroma embed implicitly.
    - retrieve() takes an optional `professor=` filter (a ChromaDB `where`
      clause on metadata). This is the fix named in planning.md >
      Anticipated Challenges #3 (cross-professor contamination): short
      review text embeds around "homework / hard," so a query can pull the
      wrong professor's reviews unless we filter by the professor metadata.

Usage:
    python embed_and_retrieve.py build
        Embed chunks.json and (re)build the ChromaDB index.

    python embed_and_retrieve.py query "How are Lijun's homeworks?"
    python embed_and_retrieve.py query "best prof for CS310" -k 5
    python embed_and_retrieve.py query "is the workload heavy?" --professor "Lijun Yin"
        Embed the query and print the top-k retrieved chunks + distances.
"""

from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

# --- Configuration (mirrors planning.md > Retrieval Approach) ---------------

BASE_DIR = Path(__file__).parent
CHUNKS_PATH = BASE_DIR / "chunks.json"
CHROMA_DIR = BASE_DIR / "chroma_db"          # gitignored local vector store

MODEL_NAME = "all-MiniLM-L6-v2"              # 384-dim sentence embeddings
COLLECTION_NAME = "professor_reviews"
TOP_K = 3                                    # planning.md default

ADD_BATCH = 200                              # chunks per Chroma add() call


# --- Stage 3: Embedding -----------------------------------------------------

@lru_cache(maxsize=1)
def get_embedder() -> SentenceTransformer:
    """Load all-MiniLM-L6-v2 once and reuse it (model load is slow)."""
    return SentenceTransformer(MODEL_NAME)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts into L2-normalized vectors.

    Normalizing means cosine similarity == dot product, which pairs with
    the collection's cosine distance space for correct ranking.
    """
    model = get_embedder()
    vectors = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=len(texts) > 1,
        convert_to_numpy=True,
    )
    return vectors.tolist()


# --- Stage 4: Vector Store --------------------------------------------------

def _client() -> chromadb.ClientAPI:
    """Persistent ChromaDB client backed by the local chroma_db/ folder."""
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def load_chunks() -> list[dict]:
    """Load the embedding-ready chunks produced by Milestone 3."""
    if not CHUNKS_PATH.exists():
        raise FileNotFoundError(
            f"{CHUNKS_PATH.name} not found. Run ingest_and_chunk.py first."
        )
    return json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))


def build_index() -> None:
    """Embed every chunk and (re)build the persistent ChromaDB collection.

    Drops any existing collection so re-runs are idempotent, then adds
    documents in batches with precomputed embeddings, metadata, and ids.
    """
    chunks = load_chunks()
    if not chunks:
        print("[warn] chunks.json is empty — nothing to embed.")
        return

    client = _client()
    # Start clean so rebuilds don't duplicate or stale-cache vectors.
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass  # collection didn't exist yet — fine
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},   # cosine distance for MiniLM
    )

    ids = [c["id"] for c in chunks]
    documents = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    print(f"[..] Embedding {len(documents)} chunks with {MODEL_NAME} ...")
    embeddings = embed_texts(documents)

    print(f"[..] Adding to ChromaDB collection '{COLLECTION_NAME}' ...")
    for start in range(0, len(ids), ADD_BATCH):
        end = start + ADD_BATCH
        collection.add(
            ids=ids[start:end],
            documents=documents[start:end],
            embeddings=embeddings[start:end],
            metadatas=metadatas[start:end],
        )

    print(f"[ok] Indexed {collection.count()} chunks -> {CHROMA_DIR.name}/")
    professors = {m["professor"] for m in metadatas}
    print(f"     professors: {len(professors)} | model: {MODEL_NAME} "
          f"| distance: cosine | top_k default: {TOP_K}")


def get_collection() -> chromadb.Collection:
    """Open the existing collection (for retrieval / generation)."""
    try:
        return _client().get_collection(COLLECTION_NAME)
    except Exception as exc:
        raise RuntimeError(
            f"Collection '{COLLECTION_NAME}' not found. "
            f"Run `python {Path(__file__).name} build` first."
        ) from exc


# --- Stage 5: Retrieval -----------------------------------------------------

def retrieve(query: str, k: int = TOP_K, professor: str | None = None) -> list[dict]:
    """Return the top-k most relevant chunks for `query`.

    Embeds the query with the same model used to build the index, then
    runs a cosine vector search against ChromaDB.

    Args:
        query: plain-language user question.
        k: number of chunks to return (planning.md default = 3).
        professor: optional exact professor name. When given, restricts
            retrieval to that professor's reviews via a metadata filter —
            the planning.md fix for cross-professor contamination.

    Returns:
        A list of dicts (closest first), each:
            {"id", "text", "metadata", "distance"}
        where smaller distance = more similar (cosine distance, 0..2).
    """
    collection = get_collection()
    query_embedding = embed_texts([query])  # same model as the index

    where = {"professor": professor} if professor else None
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    # Chroma nests results one level deep (one list per query); we sent one.
    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    return [
        {"id": i, "text": d, "metadata": m, "distance": dist}
        for i, d, m, dist in zip(ids, documents, metadatas, distances)
    ]


# --- CLI --------------------------------------------------------------------

def _print_results(query: str, hits: list[dict]) -> None:
    print(f'\nQuery: "{query}"   (top {len(hits)})')
    if not hits:
        print("  (no results — is the index built? try a different filter)")
        return
    for rank, h in enumerate(hits, 1):
        m = h["metadata"]
        print(f"\n[{rank}] {h['id']}   distance={h['distance']:.4f}")
        print(f"    {h['text']}")
        print(f"    professor={m.get('professor')!r} course={m.get('course')!r} "
              f"score={m.get('score')} difficulty={m.get('difficulty')} "
              f"date={m.get('date')!r}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Milestone 4: embed + retrieve.")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("build", help="embed chunks.json and (re)build the index")

    q = sub.add_parser("query", help="retrieve top-k chunks for a query")
    q.add_argument("text", help="the plain-language query")
    q.add_argument("-k", type=int, default=TOP_K, help=f"top-k (default {TOP_K})")
    q.add_argument("--professor", help="restrict to one professor (exact name)")

    args = ap.parse_args()

    if args.command == "build":
        build_index()
    elif args.command == "query":
        hits = retrieve(args.text, k=args.k, professor=args.professor)
        _print_results(args.text, hits)


if __name__ == "__main__":
    main()
