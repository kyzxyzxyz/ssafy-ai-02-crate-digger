"""앨범 표지 채우기: 곡마다 Genius가 주는 앨범 표지(album.cover_art_url)를 album_art_url로 붙인다.

사용법: python scripts/collect_album_art.py [--force]
곡 이미지(art_url)는 싱글 표지인 경우가 많아 곡 머리·앨범 화면에는 앨범 표지를 쓴다.
Genius /songs/{id} 응답은 data/cache/genius/에 캐시되어 있어 보통 외부 호출이 없다.
이미 album_art_url 키가 있는 곡은 건너뛴다(--force면 다시). 결과는 songs.json·songs_added.json에 반영.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.genius_client import GeniusClient  # noqa: E402
from src.collect.http_cache import ApiError  # noqa: E402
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
    todo = [r for p in files for r in tables[p] if args.force or "album_art_url" not in r]

    found, failed = 0, 0
    for rec in todo:
        try:
            album = client.song(rec["id"]).get("album") or {}
        except ApiError as e:
            failed += 1
            print(f"  [건너뜀] {rec['title']}: {e}")
            continue
        rec["album_art_url"] = album.get("cover_art_url")
        found += rec["album_art_url"] is not None

    for p in files:
        p.write_text(json.dumps(tables[p], ensure_ascii=False, indent=2), encoding="utf-8")
    recs = [r for p in files for r in tables[p]]
    same = sum(1 for r in recs if r.get("album_art_url") and r["album_art_url"] == r.get("art_url"))
    print(f"대상 {len(todo)}곡, 앨범 표지 있음 {found}곡, 실패 {failed}곡")
    print(f"곡 목록 {len(recs)}곡 중 앨범 표지 있음 {sum(1 for r in recs if r.get('album_art_url'))}곡 "
          f"(곡 이미지와 같은 곡 {same})")


if __name__ == "__main__":
    main()
