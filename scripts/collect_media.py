"""곡 듣기 링크 채우기: 곡과 관계 곡(샘플링 원곡·인터폴레이션 원곡·이 곡을 샘플링한 곡)에 YouTube 주소를 붙인다.

사용법: python scripts/collect_media.py [--force]
Genius /songs/{id} 응답의 media 목록을 쓰며, 응답은 data/cache/genius/에 캐시되어 다시 실행해도 같은 호출을 반복하지 않는다.
이미 youtube_url 키가 있는 곡은 건너뛴다(--force면 다시). 결과는 songs.json·songs_added.json에 반영.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.genius_client import GeniusClient  # noqa: E402
from src.collect.http_cache import ApiError  # noqa: E402
from src.collect.songs import youtube_url  # noqa: E402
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
    items = []  # 곡 자신 + 관계 곡 (같은 곡이 여러 번 나와도 호출은 캐시로 한 번)
    for p in files:
        for rec in tables[p]:
            items.append(rec)
            for key in ("samples", "interpolates", "sampled_in", "interpolated_by"):
                items += rec.get(key, [])
    todo = [x for x in items if args.force or "youtube_url" not in x]

    found, failed, cache = 0, 0, {}
    started = time.monotonic()
    for n, x in enumerate(todo, 1):
        if x["id"] not in cache:
            try:
                cache[x["id"]] = youtube_url(client.song(x["id"]))
            except ApiError as e:
                failed += 1
                print(f"  [건너뜀] {x['title']}: {e}")
                continue
        x["youtube_url"] = cache[x["id"]]
        found += x["youtube_url"] is not None
        if n % 100 == 0:
            print(f"[{n}/{len(todo)}] YouTube 있음 {found}  ({time.monotonic() - started:.0f}s)")

    for p in files:
        p.write_text(json.dumps(tables[p], ensure_ascii=False, indent=2), encoding="utf-8")
    recs = [r for p in files for r in tables[p]]
    print(f"\n대상 {len(todo)}건 (고유 곡 {len(cache)}개), YouTube 있음 {found}건, 실패 {failed}건")
    print(f"곡 목록 {len(recs)}곡 중 YouTube 있음 {sum(1 for r in recs if r.get('youtube_url'))}곡")


if __name__ == "__main__":
    main()
