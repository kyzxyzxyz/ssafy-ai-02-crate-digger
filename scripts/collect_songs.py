"""작업 순서 2: config.yaml의 아티스트 목록에서 샘플링 관계가 있는 곡을 모아 data/songs.json을 만든다.

사용법: python scripts/collect_songs.py [아티스트명 ...]   (인자를 주면 해당 아티스트만, 저장하지 않고 미리보기)
API 응답은 data/cache/genius/에 캐시되므로 다시 실행해도 같은 호출을 반복하지 않는다.
"""
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.genius_client import GeniusClient, GeniusError  # noqa: E402
from src.collect.musicbrainz import enrich_records  # noqa: E402
from src.collect.songs import artist_songs, build_record, find_artist, find_song  # noqa: E402

OUT = ROOT / "data" / "songs.json"


def main():
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["collect"]
    seeds = cfg["artists"]
    preview = sys.argv[1:]
    if preview:
        seeds = [a for a in seeds if a["name"] in preview] or [{"name": n, "genre": "미지정"} for n in preview]

    client = GeniusClient(min_interval=cfg["genius_min_interval"])
    records, seen = [], set()
    for seed in seeds:
        artist = find_artist(client, seed["name"])
        if not artist:
            print(f"[아티스트 없음] {seed['name']}")
            continue
        songs = artist_songs(client, artist["id"], cfg["pages_per_artist"])
        kept = 0
        for s in songs:
            if kept >= cfg["max_songs_per_artist"]:
                break
            if s["id"] in seen:
                continue
            try:
                rec = build_record(client.song(s["id"]), seed, cfg)
            except GeniusError as e:
                print(f"  [건너뜀] {s['full_title']}: {e}")
                continue
            if rec:
                seen.add(rec["id"])
                records.append(rec)
                kept += 1
                if preview:
                    src = "; ".join(f"{x['title']} - {x['artist']}" for x in rec["samples"][:3])
                    print(f"  + {rec['title']} <- {src}")
        print(f"{artist['name']} (id={artist['id']}): 후보 {len(songs)}곡 중 {kept}곡 채택 (누적 {len(records)})")

    for item in [] if preview else cfg.get("include_songs", []):
        label = f"{item['title']} - {item['artist']}"
        hit = find_song(client, item["title"], item["artist"])
        if not hit:
            print(f"[대표곡 검색 실패] {label}")
            continue
        if hit["id"] in seen:
            print(f"[대표곡 이미 포함] {label}")
            continue
        rec = build_record(client.song(hit["id"]), {"name": item["artist"], "genre": item["genre"]}, cfg)
        if rec:
            seen.add(rec["id"])
            records.append(rec)
            print(f"[대표곡 추가] {label}")
        else:
            print(f"[대표곡 샘플링 관계 없음] {label}")

    if preview:
        return
    enrich_records(records)  # 이미 받아 둔 MusicBrainz 교차 확인 결과를 다시 입힌다 (scripts/collect_musicbrainz.py)
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    by_artist = Counter(r["seed_artist"] for r in records)
    print(f"\n저장: {OUT} — 총 {len(records)}곡")
    print("아티스트별:", dict(by_artist))
    print("설명 있는 곡:", sum(1 for r in records if r["description"]))
    print("sampled_in 있는 곡:", sum(1 for r in records if r["sampled_in"]))


if __name__ == "__main__":
    try:
        main()
    except GeniusError as e:
        print(f"오류: {e}")
        sys.exit(1)
