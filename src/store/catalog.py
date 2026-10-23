"""곡 목록. 수집 스크립트 결과(data/songs.json) + 화면에서 즉석으로 추가한 곡(data/songs_added.json)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SONGS = ROOT / "data" / "songs.json"
ADDED = ROOT / "data" / "songs_added.json"


def _read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def load_songs():
    songs = {r["id"]: r for r in _read(SONGS)}
    for r in _read(ADDED):
        songs.setdefault(r["id"], r)
    return songs


def save_added(rec):
    added = [r for r in _read(ADDED) if r["id"] != rec["id"]] + [rec]
    ADDED.write_text(json.dumps(added, ensure_ascii=False, indent=2), encoding="utf-8")


def label(rec):
    year = f" ({rec['release_year']})" if rec.get("release_year") else ""
    return f"{rec['title']} — {rec['artist']}{year}"


def related_titles(rec):
    """따옴표로 써도 되는 이름: 곡명, 앨범명, 샘플링·인터폴레이션·이 곡을 샘플링한 곡 제목."""
    titles = [rec["title"], rec["full_title"], rec.get("album") or ""]
    for key in ("samples", "interpolates", "sampled_in", "interpolated_by"):
        titles += [s["title"] for s in rec.get(key, [])]
    return [t for t in titles if t]
