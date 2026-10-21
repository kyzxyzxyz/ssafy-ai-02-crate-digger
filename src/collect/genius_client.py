"""Genius API 클라이언트.

가사는 다루지 않는다: /songs 응답에서 가사 임베드 필드는 캐시 전에 제거하고,
referent의 fragment(가사 조각)도 캐시 전에 제거한다.
"""
import os

from dotenv import load_dotenv

from src.collect.http_cache import ROOT, ApiError, CachedApiClient

API_BASE = "https://api.genius.com"
CACHE_DIR = ROOT / "data" / "cache" / "genius"

# 가사 관련 필드: 저장하지 않는다
_DROP_SONG_FIELDS = ("embed_content",)
# referent·주석의 url/path에는 가사 구절이 슬러그로 들어 있다 → 출처는 https://genius.com/{주석 id}로 만든다
_DROP_REFERENT_FIELDS = ("fragment", "range", "url", "path")
_DROP_ANNOTATION_FIELDS = ("url", "share_url")

GeniusError = ApiError


class GeniusClient(CachedApiClient):
    def __init__(self, token=None, min_interval=0.5, max_retries=3, timeout=15):
        load_dotenv(ROOT / ".env")
        token = token or os.getenv("GENIUS_ACCESS_TOKEN")
        if not token:
            raise GeniusError("GENIUS_ACCESS_TOKEN이 .env에 없습니다.")
        super().__init__(API_BASE, CACHE_DIR, headers={"Authorization": f"Bearer {token}"},
                         min_interval=min_interval, max_retries=max_retries, timeout=timeout)

    def postprocess(self, data):
        data = data["response"]
        if isinstance(data.get("song"), dict):
            for field in _DROP_SONG_FIELDS:
                data["song"].pop(field, None)
        for ref in data.get("referents") or []:
            for field in _DROP_REFERENT_FIELDS:
                ref.pop(field, None)
            for a in ref.get("annotations") or []:
                for field in _DROP_ANNOTATION_FIELDS:
                    a.pop(field, None)
        return data

    def search(self, q):
        return [h["result"] for h in self.get("/search", q=q)["hits"] if h.get("type") == "song"]

    def song(self, song_id):
        return self.get(f"/songs/{song_id}", text_format="plain")["song"]

    def referents(self, song_id, max_pages=2):
        out = []
        for page in range(1, max_pages + 1):
            refs = self.get("/referents", song_id=song_id, text_format="plain", per_page=50, page=page)["referents"]
            out.extend(refs)
            if len(refs) < 50:
                break
        return out
