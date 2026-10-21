"""작업 순서 1: Genius /songs/{id} 응답에 샘플링 관계가 오는지 검증.

사용법: python scripts/test_genius.py ["곡명 아티스트" ...]
결과 요약은 docs/genius_check.json에 저장한다.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.collect.genius_client import GeniusClient, GeniusError  # noqa: E402

DEFAULT_QUERIES = [
    ("Stronger", "Kanye West"),
    ("Gold Digger", "Kanye West"),
    ("Hotline Bling", "Drake"),
    ("Harder, Better, Faster, Stronger", "Daft Punk"),
    ("Fan", "Epik High"),
]
OUT = Path(__file__).resolve().parents[1] / "docs" / "genius_check.json"


def norm(text):
    """구두점·공백·대소문자 차이를 무시하고 비교하기 위한 정규화."""
    return re.sub(r"[\W_]+", "", text.lower())


def pick_hit(hits, title, artist):
    """검색 결과에서 아티스트가 맞고 제목이 정확히 같은 곡 → 제목을 포함하는 곡 → 첫 결과 순으로 고른다."""
    same_artist = [h for h in hits if norm(artist) in norm(h["primary_artist"]["name"])]
    for h in same_artist:
        if norm(h["title"]) == norm(title):
            return h
    for h in same_artist:
        if norm(title) in norm(h["title"]):
            return h
    return hits[0] if hits else None


def summarize(song):
    rels = {}
    for r in song.get("song_relationships", []):
        if r.get("songs"):
            rels[r["relationship_type"]] = [f'{s["title"]} - {s["primary_artist"]["name"]} (id={s["id"]})'
                                            for s in r["songs"]]
    album = song.get("album") or {}
    desc = (song.get("description") or {}).get("plain", "")
    return {
        "id": song["id"],
        "full_title": song["full_title"],
        "url": song["url"],
        "album": album.get("name"),
        "release_date": song.get("release_date_for_display"),
        "producers": [a["name"] for a in song.get("producer_artists", [])],
        "writers": [a["name"] for a in song.get("writer_artists", [])],
        "description_chars": len(desc.strip()) if desc.strip() != "?" else 0,
        "relationship_types_present": sorted(rels),
        "relationships": rels,
        "response_keys": sorted(song.keys()),
    }


def main():
    queries = [(q, "") for q in sys.argv[1:]] or DEFAULT_QUERIES
    client = GeniusClient()
    results = []
    for title, artist in queries:
        q = f"{title} {artist}".strip()
        hits = client.search(q)
        hit = pick_hit(hits, title, artist) if artist else (hits[0] if hits else None)
        if not hit:
            print(f"[검색 결과 없음] {q}")
            continue
        s = summarize(client.song(hit["id"]))
        results.append(s)
        print(f"\n=== {s['full_title']}  (id={s['id']})")
        print(f"  앨범: {s['album']} | 발매: {s['release_date']}")
        print(f"  프로듀서: {', '.join(s['producers']) or '-'}")
        print(f"  작곡: {', '.join(s['writers'][:6]) or '-'}")
        print(f"  설명 길이: {s['description_chars']}자")
        for rtype, songs in s["relationships"].items():
            print(f"  [{rtype}] {len(songs)}곡: {'; '.join(songs[:3])}{' ...' if len(songs) > 3 else ''}")
        if not s["relationships"]:
            print("  (song_relationships 비어 있음)")

    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {OUT}")


if __name__ == "__main__":
    try:
        main()
    except GeniusError as e:
        print(f"오류: {e}")
        sys.exit(1)
