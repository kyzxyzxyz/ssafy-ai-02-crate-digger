"""아티스트 → 인기곡 → 샘플링 관계가 있는 곡만 골라 곡 레코드를 만든다."""
import re
import unicodedata
from datetime import datetime, timezone

# 원곡 후보에서 뺄 변형 버전 표기 (괄호 안)
_VARIANT_RE = re.compile(r"[(\[][^)\]]*\b(live|remix|demo|instrumental|edit|version|acapella|a cappella|mix)\b",
                         re.IGNORECASE)


def norm(text):
    """구두점·공백·대소문자·악센트 차이를 무시하고 비교하기 위한 정규화 (예: 'JAŸ-Z' == 'JAY-Z')."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", "", text.lower())


def _base_title(title):
    """괄호 표기를 뺀 제목 (예: '신발장 (Shoebox)' → '신발장', 'Stronger (Kanye West song)' → 'Stronger')."""
    return norm(re.sub(r"\s*[(\[].*?[)\]]", "", title)) or norm(title)


def same_title(cand_title, song_title):
    """위키 문서 제목이 이 곡 제목을 가리키는가. 'Father Stretch My Hands' ↔ 'Father Stretch My Hands, Pt. 1'도 인정."""
    c, s = _base_title(cand_title), _base_title(song_title)
    if norm(cand_title).startswith(norm(song_title)) or c == s:
        return True
    # 곡 제목이 문서 제목 + 구분자(',', ' ')로 시작하면 같은 곡의 파트 표기로 본다 ('Excursion' ≠ 'Excursions')
    c_raw = re.sub(r"\s*[(\[].*?[)\]]", "", cand_title).strip().lower()
    s_raw = song_title.strip().lower()
    return len(c) >= 6 and s_raw.startswith(c_raw) and not s_raw[len(c_raw):len(c_raw) + 1].isalnum()


def is_variant(title):
    return bool(_VARIANT_RE.search(title or ""))


def find_artist(client, name):
    """이름으로 Genius 아티스트를 찾는다. 이름이 정확히 같은 것 → 포함하는 것 순 (예: 'EPIK HIGH (에픽하이)')."""
    candidates = {}
    for hit in client.search(name):
        for a in hit.get("primary_artists") or [hit["primary_artist"]]:
            candidates[a["id"]] = a
    for a in candidates.values():
        if norm(a["name"]) == norm(name):
            return a
    for a in candidates.values():
        if norm(name) in norm(a["name"]):
            return a
    return None


def find_song(client, title, artist):
    """제목·아티스트가 정확히 맞는 곡을 검색으로 찾는다. 없으면 None (라이브 메들리 등 변형 오매칭 방지)."""
    for hit in client.search(f"{title} {artist}"):
        names = [a["name"] for a in hit.get("primary_artists") or [hit["primary_artist"]]]
        if norm(hit["title"]) == norm(title) and any(norm(artist) in norm(n) for n in names):
            return hit
    return None


def artist_songs(client, artist_id, pages):
    """인기순 곡 목록. 해당 아티스트가 주 아티스트인 곡만."""
    out = []
    for page in range(1, pages + 1):
        data = client.get(f"/artists/{artist_id}/songs", sort="popularity", per_page=50, page=page)
        for s in data["songs"]:
            primary_ids = {a["id"] for a in s.get("primary_artists") or [s["primary_artist"]]}
            if artist_id in primary_ids and not is_variant(s["title"]):
                out.append(s)
        if not data.get("next_page"):
            break
    return out


def _year(song):
    """관계 목록의 곡은 release_date_components, 곡 상세는 release_date('YYYY-MM-DD')만 준다."""
    comps = song.get("release_date_components") or {}
    if comps.get("year"):
        return comps["year"]
    date = song.get("release_date") or ""
    if date[:4].isdigit():
        return int(date[:4])
    # 발매일이 연도만 있는 곡은 표시용 문자열에만 연도가 있다 (예: "1979")
    m = re.search(r"\b(1[89]\d\d|20\d\d)\b", song.get("release_date_for_display") or "")
    return int(m.group(1)) if m else None


def _rel_item(s):
    return {
        "id": s["id"],
        "title": s["title"],
        "artist": s["primary_artist"]["name"],
        "url": s["url"],
        "release_year": _year(s),
        "pageviews": (s.get("stats") or {}).get("pageviews"),
        "art_url": s.get("song_art_image_thumbnail_url"),
    }


def youtube_url(song):
    """Genius 곡 정보의 media 목록에서 YouTube 영상 주소를 꺼낸다. 없으면 None."""
    return next((m["url"] for m in song.get("media") or [] if m.get("provider") == "youtube" and m.get("url")), None)


def _relations(song, rtype):
    for r in song.get("song_relationships", []):
        if r["relationship_type"] == rtype:
            return r.get("songs") or []
    return []


def _is_self_version(song, rel):
    """같은 아티스트의 같은 곡 변형(인스트루멘털·데모 등)은 샘플링 원곡이 아니다."""
    own = {a["id"] for a in song.get("primary_artists") or [song["primary_artist"]]}
    rel_ids = {a["id"] for a in rel.get("primary_artists") or [rel["primary_artist"]]}
    return bool(own & rel_ids) and norm(rel["title"]).startswith(norm(song["title"]))


def downstream(song, rtype, cfg):
    """이 곡을 가져다 쓴 곡 (rtype: sampled_in / interpolated_by). 조회수 순 상위 sampled_in_top개.
    sampled_in은 조회수가 낮은 곡을 잡음으로 보고 버린다. interpolated_by는 몇 곡 안 되면(상위 개수 이하)
    조회수 정보가 없어도 모두 남긴다 (예: Lost in the Fire ← Splash, Timeline은 Genius 조회수가 비어 있다)."""
    items = [s for s in _relations(song, rtype) if not is_variant(s["title"]) and not _is_self_version(song, s)]
    if not (rtype == "interpolated_by" and len(items) <= cfg["sampled_in_top"]):
        items = [s for s in items if ((s.get("stats") or {}).get("pageviews") or 0) >= cfg["sampled_in_min_pageviews"]]
    out = [_rel_item(s) for s in items]
    out.sort(key=lambda x: x["pageviews"] or 0, reverse=True)
    return out[: cfg["sampled_in_top"]]


def clean_description(song):
    text = ((song.get("description") or {}).get("plain") or "").strip()
    return "" if text == "?" else text


def build_record(song, seed, cfg, require_samples=True):
    """require_samples=False: 화면에서 원곡을 눌러 즉석으로 추가할 때처럼 샘플링 관계가 없어도 레코드를 만든다."""
    samples = [_rel_item(s) for s in _relations(song, "samples") if not _is_self_version(song, s)]
    if not samples and require_samples:
        return None
    interpolates = [_rel_item(s) for s in _relations(song, "interpolates") if not _is_self_version(song, s)]

    album = song.get("album") or {}
    credits = {p["label"]: [a["name"] for a in p["artists"]] for p in song.get("custom_performances", [])}
    return {
        "id": song["id"],
        "title": song["title"],
        "artist": song["primary_artist"]["name"],
        "featured_artists": [a["name"] for a in song.get("featured_artists", [])],
        "full_title": song["full_title"].replace("\xa0", " "),
        "url": song["url"],
        "youtube_url": youtube_url(song),
        "album": album.get("name"),
        "release_date": song.get("release_date"),
        "release_year": _year(song),
        "genre": seed["genre"],
        "seed_artist": seed["name"],
        "language": song.get("language"),
        "producers": [a["name"] for a in song.get("producer_artists", [])],
        "writers": [a["name"] for a in song.get("writer_artists", [])],
        "credits": credits,
        "recording_location": song.get("recording_location"),
        "pageviews": (song.get("stats") or {}).get("pageviews"),
        # 화면용 앨범아트와 Genius가 뽑아 둔 대표 색 (배경 블러·강조색)
        "art_url": song.get("song_art_image_url"),
        "art_thumb": song.get("song_art_image_thumbnail_url"),
        # 곡 이미지는 싱글 표지인 경우가 많아, 곡 머리·앨범 화면에는 앨범 표지를 쓴다 (없으면 곡 이미지)
        "album_art_url": album.get("cover_art_url"),
        "art_colors": [c for c in (song.get("song_art_primary_color"), song.get("song_art_secondary_color")) if c],
        "description": clean_description(song),
        "samples": samples,
        "interpolates": interpolates,
        "sampled_in": downstream(song, "sampled_in", cfg),
        "interpolated_by": downstream(song, "interpolated_by", cfg),
        "source": "genius",
        "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _clean(text):
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def summarize_description(text, max_chars):
    """설명 앞부분을 문장 단위로 max_chars 안에서 자른다."""
    text = _clean(text)
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[: end + 1] if end > max_chars // 3 else cut.rstrip() + "…"


def _rel_names(items):
    return ", ".join(f"{_clean(x['title'])} - {_clean(x['artist'])}" for x in items)


def _sample_names(items):
    """샘플링 원곡 + MusicBrainz 교차 확인 여부 + 원곡 아티스트 장르 (조건 탐색에서 '소울을 샘플링한 곡'이 걸리게)."""
    out = []
    for x in items:
        tags = []
        if x.get("mb_verified"):
            tags.append("MusicBrainz 교차 확인")
        if x.get("genres"):
            tags.append("원곡 장르 " + "/".join(x["genres"]))
        elif "genres" in x:  # MusicBrainz에서 찾지 못함: 모델이 아티스트 이름으로 장르를 짐작하지 않게 명시
            tags.append("원곡 장르 정보 없음")
        out.append(f"{_clean(x['title'])} - {_clean(x['artist'])}" + (f" [{', '.join(tags)}]" if tags else ""))
    return ", ".join(out)


def meta_text(rec, description_chars):
    """song_meta 컬렉션에 넣을 곡 1건 = 텍스트 1개. 샘플링 원곡을 포함해야 조건 탐색이 걸린다."""
    # full_title에 공동 주 아티스트와 피처링이 모두 들어 있다 (예: 'Niggas in Paris by JAŸ-Z & Kanye West')
    parts = [_clean(rec["full_title"])]
    parts.append(f"앨범: {rec['album'] or '정보 없음'}")
    parts.append(f"발매: {rec['release_year'] or '정보 없음'}")
    parts.append(f"프로듀서: {', '.join(rec['producers']) or '정보 없음'}")
    parts.append(f"작곡: {', '.join(rec['writers']) or '정보 없음'}")
    parts.append(f"샘플링: {_sample_names(rec['samples']) or '없음'}")
    if rec.get("mb_only_samples"):
        parts.append(f"MusicBrainz에만 기록된 샘플링: {_rel_names(rec['mb_only_samples'])}")
    if rec["interpolates"]:
        parts.append(f"인터폴레이션: {_rel_names(rec['interpolates'])}")
    if rec["sampled_in"]:
        parts.append(f"이 곡을 샘플링한 곡: {_rel_names(rec['sampled_in'])}")
    parts.append(f"장르: {rec['genre']}")
    summary = summarize_description(rec["description"], description_chars)
    if summary:
        parts.append(f"설명 요약: {summary}")
    return _clean(" | ".join(parts))


def meta_metadata(rec):
    """Chroma 메타데이터는 스칼라만 허용하므로 목록은 문자열로 합친다."""
    return {
        "song_id": rec["id"],
        "song_title": _clean(rec["title"]),
        "artist": _clean(rec["artist"]),
        "album": rec["album"] or "",
        "release_year": rec["release_year"] or 0,
        "genre": rec["genre"],
        "producers": ", ".join(rec["producers"]),
        "sample_artists": ", ".join(sorted({_clean(x["artist"]) for x in rec["samples"]})),
        "sample_genres": ", ".join(sorted({g for x in rec["samples"] for g in x.get("genres", [])})),
        "mb_verified": sum(bool(x.get("mb_verified")) for x in rec["samples"]),
        "url": rec["url"],
        "source_type": "song_meta",
    }
