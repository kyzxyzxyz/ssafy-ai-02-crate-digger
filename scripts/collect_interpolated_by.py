"""'이 곡을 인터폴레이션한 곡' 채우기: Genius 관계 중 interpolated_by를 곡마다 interpolated_by로 붙인다.

사용법: python scripts/collect_interpolated_by.py [--force]
샘플 트리 아래쪽(↓)에 '이 곡을 샘플링한 곡'과 함께 나온다. 고르는 기준은 src/collect/songs.py의 downstream
(몇 곡 안 되면 모두, 많으면 조회수 5,000 이상 상위 5곡).
Genius /songs/{id} 응답은 data/cache/genius/에 캐시되어 있어 보통 외부 호출이 없다.
이미 interpolated_by 키가 있는 곡은 건너뛴다(--force면 다시). 결과는 songs.json·songs_added.json에 반영.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.genius_client import GeniusClient  # noqa: E402
from src.collect.http_cache import ApiError  # noqa: E402
from src.collect.songs import downstream  # noqa: E402
from src.store.catalog import ADDED, SONGS  # noqa: E402
from src.store.chroma_store import load_config  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = load_config()["collect"]
    client = GeniusClient(min_interval=cfg["genius_min_interval"])
    files = [p for p in (SONGS, ADDED) if p.exists()]
    tables = {p: json.loads(p.read_text(encoding="utf-8")) for p in files}
    todo = [r for p in files for r in tables[p] if args.force or "interpolated_by" not in r]

    failed = 0
    for rec in todo:
        try:
            rec["interpolated_by"] = downstream(client.song(rec["id"]), "interpolated_by", cfg)
        except ApiError as e:
            failed += 1
            print(f"  [건너뜀] {rec['title']}: {e}")

    for p in files:
        p.write_text(json.dumps(tables[p], ensure_ascii=False, indent=2), encoding="utf-8")
    recs = [r for p in files for r in tables[p]]
    with_rel = [r for r in recs if r.get("interpolated_by")]
    print(f"대상 {len(todo)}곡, 실패 {failed}곡")
    print(f"곡 목록 {len(recs)}곡 중 '이 곡을 인터폴레이션한 곡' 있음 {len(with_rel)}곡, "
          f"관계 {sum(len(r['interpolated_by']) for r in with_rel)}개")


if __name__ == "__main__":
    main()
