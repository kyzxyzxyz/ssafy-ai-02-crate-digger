"""작업 순서 3: data/songs.json(+ songs_added.json) → song_meta 컬렉션 색인 (곡 1건 = 텍스트 1개, ID = Genius song id).

사용법: python scripts/index_song_meta.py [--dry-run]
--dry-run: 임베딩 호출 없이 텍스트 예시와 길이만 출력.
텍스트가 바뀌지 않은 곡은 다시 임베딩하지 않는다(text_hash 비교).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.songs import meta_metadata, meta_text  # noqa: E402
from src.store.catalog import load_songs  # noqa: E402
from src.store.chroma_store import StoreError, get_collection, load_config, upsert_documents  # noqa: E402

CHECK_QUERIES = [
    "Daft Punk를 샘플링한 곡",
    "Ray Charles 원곡을 쓴 곡",
    "J Dilla가 프로듀싱한 곡",
    "소울 곡을 샘플링한 한국 힙합",
]


def main():
    cfg = load_config()
    records = list(load_songs().values())  # songs.json + 화면에서 추가한 곡(songs_added.json)
    ids = [str(r["id"]) for r in records]
    texts = [meta_text(r, cfg["meta"]["description_chars"]) for r in records]
    metas = [meta_metadata(r) for r in records]
    lengths = sorted(len(t) for t in texts)
    print(f"곡 {len(records)}건, 텍스트 길이 최소 {lengths[0]} / 중앙 {lengths[len(lengths) // 2]} / 최대 {lengths[-1]}자")

    if "--dry-run" in sys.argv:
        print("\n예시:\n" + texts[0])
        return

    store = get_collection(cfg["store"]["song_meta_collection"], cfg)
    changed, kept = upsert_documents(store, ids, texts, metas, cfg["store"]["embed_batch_size"])
    print(f"색인 완료: 신규·변경 {changed}건, 변경 없음 {kept}건, 컬렉션 총 {store._collection.count()}건")

    for q in CHECK_QUERIES:
        print(f"\n[검색] {q}")
        for doc, score in store.similarity_search_with_score(q, k=3):
            m = doc.metadata
            print(f"  {score:.3f}  {m['song_title']} - {m['artist']}  (샘플: {m['sample_artists'][:60]})")


if __name__ == "__main__":
    try:
        main()
    except StoreError as e:
        print(f"오류: {e}")
        sys.exit(1)
