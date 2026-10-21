"""외부 문서 청킹과 song_docs 컬렉션 색인 (F2005).

청크 ID: {song_id}:{doc_id}:{순번} — 여러 곡이 같은 문서를 수집해도 서로 덮어쓰지 않는다.
"""
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.store.chroma_store import upsert_documents


def make_splitter(cfg):
    return RecursiveCharacterTextSplitter(chunk_size=cfg["chunk"]["size"], chunk_overlap=cfg["chunk"]["overlap"],
                                          separators=["\n## ", "\n\n", "\n", ". ", " ", ""])


def chunk_bundle(bundle, splitter):
    """곡 1건의 수집 결과 → (ids, texts, metadatas). 청크 앞에 문서 제목을 붙여 검색 시 맥락을 준다."""
    ids, texts, metas = [], [], []
    song_id = bundle["song_id"]
    song_title = bundle["full_title"]
    for doc in bundle["docs"]:
        for i, chunk in enumerate(splitter.split_text(doc["text"])):
            ids.append(f"{song_id}:{doc['doc_id']}:{i}")
            texts.append(f"[{doc['title']}]\n{chunk}")
            metas.append({
                "song_id": song_id,
                "song_title": song_title,
                "doc_title": doc["title"],
                "url": doc["url"],
                "doc_id": doc["doc_id"],
                "query": doc["query"],
                "source_type": doc["source_type"],
                "relation": doc["relation"],
                "verified": doc["verified"],
                "lang": doc["lang"],
                "license": doc["license"],
                "chunk_index": i,
                "collected_at": doc["collected_at"],
            })
    return ids, texts, metas


def index_bundle(store, bundle, splitter, batch_size):
    """곡 1건의 청크를 upsert하고, 문서가 줄어 남게 된 예전 청크는 지운다. 반환: (변경, 유지, 삭제)."""
    ids, texts, metas = chunk_bundle(bundle, splitter)
    old = set(store.get(where={"song_id": bundle["song_id"]}, include=[])["ids"])
    stale = sorted(old - set(ids))
    if stale:
        store.delete(ids=stale)
    if not ids:
        return 0, 0, len(stale)
    changed, kept = upsert_documents(store, ids, texts, metas, batch_size)
    return changed, kept, len(stale)
