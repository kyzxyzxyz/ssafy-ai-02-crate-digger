"""MusicBrainz로 Genius 샘플링 관계를 교차 확인하고, 샘플링 원곡 아티스트의 장르 태그를 얻는다.

- 녹음(recording) 사이의 "samples material" 관계: direction forward = 이 녹음이 대상을 샘플링, backward = 대상이 이 녹음을 샘플링
- 데이터는 CC0. 키 불필요, 초당 1회 이하, User-Agent에 앱 이름·연락처 필수 (NF2006)
"""
import re

from src.collect.http_cache import ROOT, CachedApiClient
from src.collect.songs import is_variant, norm, same_title

API_BASE = "https://musicbrainz.org/ws/2"
CACHE_DIR = ROOT / "data" / "cache" / "musicbrainz"
LICENSE = "CC0 (MusicBrainz 핵심 데이터)"

# 장르가 아닌 흔한 태그
_NOT_GENRE = {"american", "usa", "us", "british", "uk", "english", "french", "german", "japanese", "korean",
              "seen live", "male vocalists", "female vocalists", "composer", "producer", "singer-songwriter",
              "death by murder", "murdered", "deceased", "dead", "rapper", "dj", "server name", "hiphop"}


def _lucene(text):
    """검색어 구문 안에서 문제가 되는 문자를 뺀다."""
    return re.sub(r'[\\"+\-!(){}\[\]^~*?:/&|]', " ", text or "").strip()


def _plain_artist(name):
    """'EPIK HIGH (에픽하이)' → 'EPIK HIGH'"""
    return re.sub(r"\s*\(.*?\)", "", name or "").strip() or name


def _credit(entity):
    return " & ".join(a.get("name", "") for a in entity.get("artist-credit", []))


def same_artist(a, b):
    a, b = norm(_plain_artist(a)), norm(_plain_artist(b))
    return bool(a and b) and (a in b or b in a)


class MusicBrainzClient(CachedApiClient):
    def __init__(self, min_interval=1.1):
        super().__init__(API_BASE, CACHE_DIR, min_interval=min_interval)

    def find_recordings(self, title, artist, limit):
        q = f'recording:"{_lucene(title)}" AND artist:"{_lucene(_plain_artist(artist))}"'
        recs = self.get("/recording", query=q, limit=limit, fmt="json").get("recordings", [])
        ok = [r for r in recs if same_title(r["title"], title) and same_artist(_credit(r), artist)
              and not is_variant(r["title"])]  # 'Gold Digger (Kraddy remix)' 같은 변형 제외
        # 같은 곡의 녹음이 여러 개다. 관계는 대표 녹음에 달려 있는 경우가 많아 실린 음반이 많은 순으로 본다
        return sorted(ok, key=lambda r: len(r.get("releases", [])), reverse=True)

    def sample_relations(self, mbid):
        d = self.get(f"/recording/{mbid}", inc="recording-rels+artist-credits", fmt="json")
        samples, sampled_by = [], []
        for rel in d.get("relations", []):
            if rel.get("type") != "samples material" or rel.get("target-type") != "recording":
                continue
            t = rel["recording"]
            item = {"mbid": t["id"], "title": t["title"], "artist": _credit(t),
                    "url": f"https://musicbrainz.org/recording/{t['id']}"}
            (samples if rel["direction"] == "forward" else sampled_by).append(item)
        return samples, sampled_by

    def artist_genres(self, name, n):
        arts = self.get("/artist", query=f'artist:"{_lucene(name)}"', limit=3, fmt="json").get("artists", [])
        same = [a for a in arts if a.get("score", 0) >= 90 and norm(a["name"]) == norm(_plain_artist(name))]
        if len(same) != 1:
            # 같은 이름의 아티스트가 여럿이면(예: 펑크 그룹 Thunder and Lightning vs 메탈 밴드) 장르를 붙이지 않는다
            return []
        tags = sorted(same[0].get("tags", []), key=lambda t: t.get("count", 0), reverse=True)
        return [t["name"] for t in tags if t["name"].lower() not in _NOT_GENRE][:n]


def genre_like(artist_tags, n, min_artists=2):
    """태그는 사용자가 자유롭게 붙여 'server name' 같은 잡음이 있다. 여러 아티스트에 쓰인 태그만 장르로 인정한다."""
    freq = {}
    for tags in artist_tags.values():
        for t in set(tags):
            freq[t] = freq.get(t, 0) + 1
    return {a: [t for t in tags if freq[t] >= min_artists][:n] for a, tags in artist_tags.items()}


def cross_check(client, rec, cfg):
    """곡 1건: MusicBrainz 녹음을 찾아 샘플링 관계를 가져오고 Genius 관계와 맞춰 본다."""
    cands = client.find_recordings(rec["title"], rec["artist"], cfg["search_limit"])
    result = {"found": bool(cands), "mbid": None, "url": None, "checked": 0, "samples": [], "sampled_by": []}
    for r in cands[: cfg["max_recordings"]]:
        samples, sampled_by = client.sample_relations(r["id"])
        result["checked"] += 1
        if result["mbid"] is None or samples:
            result.update(mbid=r["id"], url=f"https://musicbrainz.org/recording/{r['id']}",
                          samples=samples, sampled_by=sampled_by)
        if samples:
            break
    return result


def apply_cross_check(rec, mb, genres):
    """songs.json 레코드에 교차 확인 결과를 넣는다 (Genius 관계에 mb_verified, 원곡 장르, MusicBrainz에만 있는 샘플)."""
    rec["musicbrainz"] = {k: mb[k] for k in ("found", "mbid", "url", "checked")} if mb else {"found": False}
    matched = set()
    mb_samples = (mb or {}).get("samples", [])

    def match(s):
        for i, m in enumerate(mb_samples):
            titles_ok = same_title(m["title"], s["title"]) or same_title(s["title"], m["title"])
            if titles_ok and same_artist(m["artist"], s["artist"]):
                return i
        return None

    for key in ("samples", "interpolates"):
        for s in rec.get(key, []):
            hit = match(s)
            s["mb_verified"] = hit is not None
            if hit is not None:
                matched.add(hit)
                s["mb_url"] = mb_samples[hit]["url"]
            if key == "samples":
                s["genres"] = genres.get(s["artist"], [])
    rec["mb_only_samples"] = [m for i, m in enumerate(mb_samples) if i not in matched]
    return rec


def mb_doc_text(rec):
    """song_docs에 넣을 MusicBrainz 교차 확인 문서 본문."""
    mb = rec.get("musicbrainz") or {}
    if not mb.get("found"):
        return ""
    lines = [f"MusicBrainz 녹음 기록에서 {rec['title']} ({rec['artist']})의 샘플링 관계를 확인한 결과."]
    for s in rec.get("samples", []):
        state = "Genius와 MusicBrainz 모두 기록" if s.get("mb_verified") else "Genius에만 기록, MusicBrainz에는 없음"
        genre = f" (원곡 아티스트 장르: {', '.join(s['genres'])})" if s.get("genres") else ""
        lines.append(f"- 샘플링: {s['title']} - {s['artist']}: {state}{genre}")
    for m in rec.get("mb_only_samples", []):
        lines.append(f"- 샘플링: {m['title']} - {m['artist']}: MusicBrainz에만 기록, Genius에는 없음")
    if not rec.get("samples") and not rec.get("mb_only_samples"):
        lines.append("- 샘플링 관계 기록 없음")
    return "\n".join(lines)


MB_FILE = ROOT / "data" / "musicbrainz.json"


def load_results():
    import json
    if MB_FILE.exists():
        return json.loads(MB_FILE.read_text(encoding="utf-8"))
    return {"songs": {}, "artist_genres": {}}


def enrich_records(records):
    """저장된 교차 확인 결과를 곡 레코드에 다시 입힌다 (collect_songs.py가 songs.json을 새로 쓸 때 사용)."""
    data = load_results()
    if not data["songs"]:
        return records
    for rec in records:
        apply_cross_check(rec, data["songs"].get(str(rec["id"])), data["artist_genres"])
    return records
