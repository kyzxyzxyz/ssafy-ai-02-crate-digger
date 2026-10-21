"""MusicBrainz 교차 확인: 곡마다 녹음의 "samples material" 관계를 가져와 Genius 샘플링 관계와 맞춰 보고,
샘플링 원곡 아티스트의 장르 태그를 붙인다. 결과는 data/musicbrainz.json, songs.json(·songs_added.json)에 반영.

사용법: python scripts/collect_musicbrainz.py [--limit N] [--force]
초당 1회 이하로 호출하고 응답은 data/cache/musicbrainz/에 캐시한다.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.http_cache import ApiError  # noqa: E402
from src.collect.musicbrainz import (MB_FILE, MusicBrainzClient, apply_cross_check, cross_check,  # noqa: E402
                                     genre_like, load_results)
from src.store.catalog import ADDED, SONGS  # noqa: E402
from src.store.chroma_store import load_config  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = load_config()["musicbrainz"]
    files = [p for p in (SONGS, ADDED) if p.exists()]
    tables = {p: json.loads(p.read_text(encoding="utf-8")) for p in files}
    records = [r for p in files for r in tables[p]]
    if args.limit:
        records = records[: args.limit]

    data = load_results()
    client = MusicBrainzClient(min_interval=cfg["min_interval"])
    started = time.monotonic()
    for n, rec in enumerate(records, 1):
        key = str(rec["id"])
        if key in data["songs"] and not args.force:
            continue
        try:
            data["songs"][key] = cross_check(client, rec, cfg)
        except ApiError as e:
            print(f"[{n}/{len(records)}] 실패 {rec['full_title']}: {e}")
            continue
        r = data["songs"][key]
        print(f"[{n}/{len(records)}] {rec['full_title']}: 녹음 {'있음' if r['found'] else '없음'}, "
              f"샘플 {len(r['samples'])}, 이 곡을 샘플링 {len(r['sampled_by'])}  ({time.monotonic() - started:.0f}s)",
              flush=True)
        MB_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    tags = data.setdefault("artist_tags", {})  # 아티스트별 원시 태그 (상위 8개)
    artists = sorted({s["artist"] for r in records for s in r["samples"]} - set(tags))
    for i, name in enumerate(artists, 1):
        try:
            tags[name] = client.artist_genres(name, 8)
        except ApiError as e:
            print(f"  [장르 실패] {name}: {e}")
        if i % 25 == 0:
            print(f"  원곡 아티스트 장르 {i}/{len(artists)}", flush=True)
            MB_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    data["artist_genres"] = genre_like(tags, cfg["genre_tags"])
    MB_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    for p, table in tables.items():
        for rec in table:
            apply_cross_check(rec, data["songs"].get(str(rec["id"])), data["artist_genres"])
        p.write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")

    all_recs = [r for t in tables.values() for r in t]
    gs = [s for r in all_recs for s in r["samples"]]
    print(f"\nMusicBrainz 녹음 찾음 {sum(r['musicbrainz']['found'] for r in all_recs)}/{len(all_recs)}곡, "
          f"Genius 샘플 {len(gs)}개 중 교차 확인 {sum(s.get('mb_verified', False) for s in gs)}개, "
          f"MusicBrainz에만 있는 샘플 {sum(len(r['mb_only_samples']) for r in all_recs)}개, "
          f"장르 태그 있는 원곡 {sum(bool(s.get('genres')) for s in gs)}개")


if __name__ == "__main__":
    main()
