"""작업 순서 4-2: data/docs/*.json → 청킹 → song_docs 컬렉션 색인.

사용법: python scripts/index_song_docs.py
텍스트가 바뀌지 않은 청크는 다시 임베딩하지 않는다. 청크 크기·중복은 config.yaml의 chunk.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.store.chroma_store import StoreError, get_collection, load_config  # noqa: E402
from src.store.song_docs import index_bundle, make_splitter  # noqa: E402

DOCS_DIR = ROOT / "data" / "docs"


def main():
    cfg = load_config()
    store = get_collection(cfg["store"]["song_docs_collection"], cfg)
    splitter = make_splitter(cfg)
    files = sorted(DOCS_DIR.glob("*.json"))
    totals = Counter()
    for n, f in enumerate(files, 1):
        bundle = json.loads(f.read_text(encoding="utf-8"))
        changed, kept, removed = index_bundle(store, bundle, splitter, cfg["store"]["embed_batch_size"])
        totals.update(changed=changed, kept=kept, removed=removed)
        if changed or removed:
            print(f"[{n}/{len(files)}] {bundle['full_title']}: 신규·변경 {changed}, 유지 {kept}, 삭제 {removed}",
                  flush=True)

    print(f"\n곡 {len(files)}건 색인: 신규·변경 {totals['changed']}, 유지 {totals['kept']}, 삭제 {totals['removed']}")
    print(f"song_docs 컬렉션 총 청크 {store._collection.count()}개 "
          f"(chunk_size={cfg['chunk']['size']}, overlap={cfg['chunk']['overlap']})")
    metas = store.get(include=["metadatas"])["metadatas"]
    print("출처 유형별 청크:", dict(Counter(m["source_type"] for m in metas)))


if __name__ == "__main__":
    try:
        main()
    except StoreError as e:
        print(f"오류: {e}")
        sys.exit(1)
