"""ChromaDB 컬렉션 관리. 임베딩은 SSAFY GMS(OpenAI 호환)를 쓴다."""
import hashlib
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

ROOT = Path(__file__).resolve().parents[2]


class StoreError(RuntimeError):
    pass


def load_config():
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def get_embeddings(cfg):
    load_dotenv(ROOT / ".env")
    key = os.getenv("GMS_API_KEY")
    if not key:
        raise StoreError("GMS_API_KEY가 .env에 없습니다.")
    return OpenAIEmbeddings(model=cfg["llm"]["embedding_model"], base_url=cfg["llm"]["base_url"], api_key=key)


def get_collection(name, cfg=None):
    cfg = cfg or load_config()
    return Chroma(
        collection_name=name,
        embedding_function=get_embeddings(cfg),
        persist_directory=str(ROOT / cfg["store"]["persist_dir"]),
        collection_metadata={"hnsw:space": "cosine"},
    )


def text_hash(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def upsert_documents(store, ids, texts, metadatas, batch_size):
    """텍스트가 바뀐 청크만 임베딩해서 upsert한다. 반환: (새로 넣거나 바꾼 수, 그대로 둔 수)."""
    existing = store.get(ids=ids, include=["metadatas"])
    known = {i: (m or {}).get("text_hash") for i, m in zip(existing["ids"], existing["metadatas"])}

    todo = []
    for i, t, m in zip(ids, texts, metadatas):
        h = text_hash(t)
        if known.get(i) != h:
            todo.append((i, t, {**m, "text_hash": h}))

    for start in range(0, len(todo), batch_size):
        batch = todo[start:start + batch_size]
        store.add_texts(texts=[t for _, t, _ in batch], metadatas=[m for _, _, m in batch],
                        ids=[i for i, _, _ in batch])
    return len(todo), len(ids) - len(todo)
