"""곡 듣기 링크: Genius 곡 정보의 media 목록에 있는 YouTube 주소.

곡 목록(songs.json)과 그 관계 곡에는 scripts/collect_media.py가 미리 채워 둔다. 화면에서 새로 추가한 곡의
관계 곡처럼 비어 있는 경우만 여기서 Genius에 물어본다(응답은 data/cache/genius/에 캐시, NF2002).
"""
from src.collect.genius_client import GeniusClient
from src.collect.http_cache import ApiError
from src.collect.songs import youtube_url


def fill_youtube(items, cfg):
    """관계 목록에서 youtube_url 키가 없는 곡만 Genius로 채운다. 실패하면 링크 없음(None)으로 둔다."""
    todo = [r for r in items if r.get("id") is not None and "youtube_url" not in r]
    if not todo:
        return
    genius = GeniusClient(min_interval=cfg["collect"]["genius_min_interval"])
    for r in todo:
        try:
            r["youtube_url"] = youtube_url(genius.song(r["id"]))
        except ApiError:
            r["youtube_url"] = None
