"""아티스트 화면용 집계: 목록에 있는 그 아티스트의 곡을 앨범별로 묶는다.

수집 목록(songs.json + songs_added.json) 기준이라 전체 디스코그래피가 아니다. 아티스트는 수집 기준 아티스트(seed_artist).
"""
from collections import defaultdict

SINGLES = "싱글·기타"


def artist_names(songs):
    return sorted({r["seed_artist"] for r in songs.values()}, key=str.lower)


def artist_page(songs, name):
    """{"name", "stats": {...}, "albums": [{"name", "year", "art", "songs": [...]}, …]} — 앨범은 발매 연도 순."""
    rows = [r for r in songs.values() if r["seed_artist"] == name]
    by_album = defaultdict(list)
    for r in rows:
        by_album[r.get("album") or SINGLES].append(r)

    albums = []
    for album, items in by_album.items():
        items.sort(key=lambda r: (r.get("release_date") or str(r.get("release_year") or "9999"), r["title"].lower()))
        years = [r["release_year"] for r in items if r.get("release_year")]
        albums.append({
            "name": album, "year": min(years) if years else None,
            "art": next((r.get("art_url") for r in items if r.get("art_url")), None),
            "songs": [{"id": r["id"], "title": r["title"], "artist": r["artist"], "year": r.get("release_year"),
                       "art": r.get("art_url") or r.get("art_thumb"),
                       "up": len(r.get("samples", [])) + len(r.get("interpolates", [])),
                       "down": len(r.get("sampled_in", []))} for r in items],
        })
    # 연도 순, 연도 모르는 앨범과 '싱글·기타'는 뒤로
    albums.sort(key=lambda a: (a["name"] == SINGLES, a["year"] is None, a["year"] or 0, a["name"].lower()))

    years = [r["release_year"] for r in rows if r.get("release_year")]
    stats = {"songs": len(rows), "albums": sum(a["name"] != SINGLES for a in albums),
             "relations": sum(s["up"] for a in albums for s in a["songs"]),
             "years": f"{min(years)}–{max(years)}" if years else "연도 미상"}
    return {"name": name, "stats": stats, "albums": albums}
