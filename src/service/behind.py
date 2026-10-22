"""곡 머리 아래 '제작 비하인드 · 크레딧': 이미 수집한 Genius 곡 설명·아티스트 검증 주석과 크레딧을 화면용으로 고른다.

새로 수집하지 않고 songs.json의 description·credits와 data/docs/{id}.json의 검증 주석만 쓴다.
대화 답변·샘플 트리와 달리 가사 걸러내기(redact_lyrics)를 하지 않는다: 주석 원문을 그대로 보여 주는 화면이라
따옴표 인용을 지우면 곡명·인용문까지 빠져 읽기 어렵다. 저장소는 프라이빗·개인 사용 전제다.
"""
import json
import re

from src.service.explore import DOCS_DIR

# (묶음 이름, 크레딧 역할) — songs.json에 실제로 많이 나오는 역할 순. 여기 없는 역할은 '연주·보컬'로 모은다.
GROUPS = [
    ("제작", ["Producer", "Co-Producer", "Additional Production", "Executive Producer", "Programmer", "Drum Programmer",
             "Additional Arranger"]),
    ("작사·작곡", ["Writer", "Composer", "Lyricist"]),
    ("녹음·믹싱·마스터링", ["Recorded At", "Recording Engineer", "Engineer", "Engineered At", "Mixing Engineer", "Mixed At",
                     "Mastering Engineer", "Mastered At"]),
    ("발매", ["Label", "Artwork"]),
]
PLAYERS = "연주·보컬"
# 화면에 보여 줘도 곡 이해에 도움이 적은 역할 (권리·유통·뮤직비디오·보조 엔지니어)
_SKIP = re.compile(r"^(Video |Assistant |Publisher|Copyright|Phonographic|Distributor)")
_URL_LINE = re.compile(r"^\s*https?://\S+\s*$", re.MULTILINE)


def _clean(text):
    text = _URL_LINE.sub("", text or "")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def credit_groups(rec):
    """[(묶음 이름, [(역할, [이름…]), …]), …] — 비어 있는 묶음은 뺀다."""
    credits = dict(rec.get("credits") or {})
    if rec.get("producers"):
        credits["Producer"] = rec["producers"]
    if rec.get("writers"):
        credits["Writer"] = rec["writers"]
    if rec.get("recording_location"):
        credits["Recorded At"] = [s.strip() for s in rec["recording_location"].split(";") if s.strip()]
    used, out = set(), []
    for name, roles in GROUPS:
        rows = [(r, credits[r]) for r in roles if credits.get(r)]
        used.update(roles)
        if rows:
            out.append((name, rows))
    players = [(r, v) for r, v in credits.items() if v and r not in used and not _SKIP.match(r)]
    if players:
        out.insert(len(out) - 1 if out and out[-1][0] == "발매" else len(out), (PLAYERS, players))
    return out


def load_behind(rec):
    """{"about": 곡 설명, "verified": [{"author", "text", "url"}], "credits": credit_groups(rec)}"""
    path = DOCS_DIR / f"{rec['id']}.json"
    docs = json.loads(path.read_text(encoding="utf-8")).get("docs", []) if path.exists() else []
    verified = []
    for d in docs:
        if d["source_type"] == "genius_annotation" and d.get("verified") and d.get("relation") == "self":
            author = re.search(r"\(([^()]+)\)\s*$", d["title"])
            text = re.sub(r"^작성자:.*\n", "", d.get("text") or "")  # 수집 때 붙인 작성자 줄은 머리에 따로 보여 준다
            verified.append({"author": author.group(1) if author else "아티스트",
                             "text": _clean(text), "url": d.get("url")})
    return {"about": _clean(rec.get("description")), "verified": verified, "credits": credit_groups(rec)}
