"""아티스트 화면용 집계: 그 아티스트가 직접 발매한(Genius 주 아티스트인) 곡을 앨범별로 묶는다.

수집 목록(songs.json + songs_added.json) 기준이라 전체 디스코그래피가 아니다.
수집 기준 아티스트(seed_artist)가 아니라 발매 아티스트로 나눈다: Michael Jackson 목록에서 수집한
Drake 'Don't Matter to Me'는 Drake, Madlib 목록에서 수집한 Freddie Gibbs 곡은 Freddie Gibbs로 간다.
"""
import re
import unicodedata
from collections import defaultdict

SINGLES = "싱글·기타"


def _norm(name):
    # 'JAŸ-Z'와 'JAY-Z', 'EPIK HIGH (에픽하이)'와 'Epik High'를 같은 이름으로 보려고 악센트·기호·대소문자를 없앤다
    name = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", "", name.casefold())


def release_artist(rec, seeds):
    """곡을 발매한 아티스트 이름 (아티스트 선택 목록에 쓰는 표기).
    수집 기준 아티스트 이름이 Genius 주 아티스트에 들어 있으면 그 이름, 아니면 Genius 주 아티스트 그대로."""
    main = _norm(rec["artist"])
    if _norm(rec["seed_artist"]) in main:
        return rec["seed_artist"]
    return next((s for s in seeds if _norm(s) in main), rec["artist"])


def song_artists(songs):
    """{song_id: 발매 아티스트}"""
    seeds = sorted({r["seed_artist"] for r in songs.values()}, key=len, reverse=True)  # 긴 이름부터 맞춘다
    return {i: release_artist(r, seeds) for i, r in songs.items()}


def artist_names(songs):
    return sorted(set(song_artists(songs).values()), key=str.lower)


def _song(r):
    return {"id": r["id"], "title": r["title"], "artist": r["artist"], "year": r.get("release_year"),
            "art": r.get("art_url") or r.get("art_thumb"),
            "up": len(r.get("samples", [])) + len(r.get("interpolates", [])), "down": len(r.get("sampled_in", [])) + len(r.get("interpolated_by", []))}


def _album_year(years):
    """앨범 발매 연도: 수록곡 연도 중 가장 많은 해 (같으면 이른 해).
    가장 이른 해를 쓰면 앨범 전에 먼저 나온 싱글 때문에 틀린다 (Piñata는 2014년 앨범인데 2011년 싱글 Thuggin'이 있다)."""
    if not years:
        return None
    return min(set(years), key=lambda y: (-years.count(y), y))


def artist_page(songs, name):
    """{"name", "stats": {...}, "albums": [{"name", "year", "art", "songs": [...]}, …]} — 앨범은 발매 연도 순."""
    owner = song_artists(songs)
    rows = [r for i, r in songs.items() if owner[i] == name]
    by_album = defaultdict(list)
    for r in rows:
        by_album[r.get("album") or SINGLES].append(r)

    albums = []
    for album, items in by_album.items():
        items.sort(key=lambda r: (r.get("release_date") or str(r.get("release_year") or "9999"), r["title"].lower()))
        years = [r["release_year"] for r in items if r.get("release_year")]
        albums.append({"name": album, "year": _album_year(years),
                       # 앨범 카드·앨범 화면 LP 라벨은 앨범 표지 (없으면 수록곡 이미지)
                       "art": next((r.get("album_art_url") or r.get("art_url") for r in items
                                    if r.get("album_art_url") or r.get("art_url")), None),
                       "songs": [_song(r) for r in items]})
    # 연도 순, 연도 모르는 앨범과 '싱글·기타'는 뒤로
    albums.sort(key=lambda a: (a["name"] == SINGLES, a["year"] is None, a["year"] or 0, a["name"].lower()))

    years = [r["release_year"] for r in rows if r.get("release_year")]
    stats = {"songs": len(rows), "albums": sum(a["name"] != SINGLES for a in albums),
             "relations": sum(s["up"] for a in albums for s in a["songs"]),
             "years": f"{min(years)}–{max(years)}" if years else "연도 미상"}
    return {"name": name, "stats": stats, "albums": albums}


def producer_page(songs, name):
    """프로듀서 화면: 수집된 곡 중 그 사람이 프로듀싱한 곡을 발매 아티스트별로 묶는다.
    {"name", "stats", "groups": [{"name": 발매 아티스트, "art", "songs": [...]}]} — 곡이 많은 아티스트부터."""
    owner = song_artists(songs)
    key = _norm(name)
    rows = [r for r in songs.values() if any(_norm(p) == key for p in r.get("producers", []))]
    by_artist = defaultdict(list)
    for r in rows:
        by_artist[owner[r["id"]]].append(r)
    groups = []
    for artist, items in by_artist.items():
        items.sort(key=lambda r: (r.get("release_year") or 9999, r["title"].lower()))
        groups.append({"name": artist, "year": None,
                       "art": next((r.get("album_art_url") or r.get("art_url") for r in items
                                    if r.get("album_art_url") or r.get("art_url")), None),
                       "songs": [_song(r) for r in items]})
    groups.sort(key=lambda g: (-len(g["songs"]), g["name"].lower()))
    years = [r["release_year"] for r in rows if r.get("release_year")]
    stats = {"songs": len(rows), "artists": len(groups),
             "relations": sum(s["up"] for g in groups for s in g["songs"]),
             "years": f"{min(years)}–{max(years)}" if years else "연도 미상"}
    return {"name": name, "stats": stats, "groups": groups}
