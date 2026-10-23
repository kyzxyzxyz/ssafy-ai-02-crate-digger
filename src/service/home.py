"""메인(홈) 화면용 집계: 곡 목록 통계, 둘러보기 좋은 곡, 여러 곡에 샘플링된 원곡.

새로 수집하지 않고 songs.json(+ songs_added.json)과 data/docs/*.json만 읽는다.
"""
import json
from collections import defaultdict

from src.service.explore import DOCS_DIR


def _verified_notes(song_id):
    path = DOCS_DIR / f"{song_id}.json"
    if not path.exists():
        return 0
    docs = json.loads(path.read_text(encoding="utf-8")).get("docs", [])
    return sum(d["source_type"] == "genius_annotation" and bool(d.get("verified")) and d.get("relation") == "self"
               for d in docs)


def featured(songs, n=8):
    """샘플 트리 위아래가 고르게 차 있고 아티스트 설명·교차 확인이 있는 곡 순. 아티스트당 1곡."""
    rows = []
    for r in songs.values():
        up = len(r.get("samples", [])) + len(r.get("interpolates", []))
        down = len(r.get("sampled_in", [])) + len(r.get("interpolated_by", []))
        if not up or not r.get("art_url"):
            continue
        notes = _verified_notes(r["id"])
        mb = sum(bool(s.get("mb_verified")) for s in r.get("samples", []))
        score = min(up, 4) * 2 + min(down, 5) + min(notes, 5) * 2 + min(mb, 2) * 2
        rows.append((score, r, up, down, notes))
    rows.sort(key=lambda x: -x[0])
    out, seen = [], set()
    for _, r, up, down, notes in rows:
        if r["seed_artist"] in seen:
            continue
        seen.add(r["seed_artist"])
        out.append({"id": r["id"], "title": r["title"], "artist": r["artist"], "year": r.get("release_year"),
                    "art": r.get("art_url") or r.get("art_thumb"), "up": up, "down": down, "notes": notes})
        if len(out) >= n:
            break
    return out


def most_sampled(songs, n=6):
    """목록의 여러 곡이 샘플링한 원곡: [{"title", "artist", "art", "year", "by": [{"id", "title", "artist", "year", "art"}, …]}]"""
    by = defaultdict(list)
    info = {}
    for r in songs.values():
        for s in r.get("samples", []):
            key = s.get("id") or (s["title"], s["artist"])
            by[key].append({"id": r["id"], "title": r["title"], "artist": r["artist"], "year": r.get("release_year"),
                            "art": r.get("art_url") or r.get("art_thumb")})
            info.setdefault(key, s)
    ranked = sorted((k for k in by if len(by[k]) >= 2), key=lambda k: -len(by[k]))[:n]
    return [{"title": info[k]["title"], "artist": info[k]["artist"], "art": info[k].get("art_url"),
             "year": info[k].get("release_year"), "by": by[k]} for k in ranked]


def stats(songs):
    originals = {s.get("id") or (s["title"], s["artist"]) for r in songs.values() for s in r.get("samples", [])}
    return {"songs": len(songs), "artists": len({r["seed_artist"] for r in songs.values()}),
            "relations": sum(len(r.get("samples", [])) + len(r.get("interpolates", [])) for r in songs.values()),
            "originals": len(originals)}
