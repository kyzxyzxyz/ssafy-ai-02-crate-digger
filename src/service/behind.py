"""곡 머리 아래 '제작 비하인드 · 크레딧': 이미 수집한 Genius 곡 설명·아티스트 검증 주석과 크레딧을 화면용으로 고른다.

새로 수집하지 않고 songs.json의 description·credits와 data/docs/{id}.json의 검증 주석만 쓴다.
대화 답변·샘플 트리와 달리 가사 걸러내기(redact_lyrics)를 하지 않는다: 주석 원문을 그대로 보여 주는 화면이라
따옴표 인용을 지우면 곡명·인용문까지 빠져 읽기 어렵다. 저장소는 프라이빗·개인 사용 전제다.
"""
import json
import re

from src.rag.llm import call_json, get_chat
from src.service.explore import DOCS_DIR

TRANSLATE_SYSTEM = """너는 음악 해설 번역가다. 사용자가 준 영어 음악 해설을 자연스러운 한국어로 옮긴다.

규칙
1. 사람 이름, 곡명, 앨범명, 레이블·스튜디오 이름은 원문 그대로 둔다.
2. 따옴표 안에 인용된 가사 구절은 번역하지 않고 원문 그대로 둔다.
3. 내용을 더하거나 빼지 않는다. 문단 구분은 원문과 같게 한다.
4. 1인칭 해설(I, we)은 "저는", "우리는"처럼 화자의 말투를 살린다.

출력: 다른 설명 없이 JSON 객체만. 예: {"ko": "번역문"}"""

# 크레딧 역할 이름 (Genius 표기 → 화면용 한국어). 여기 없는 역할은 원문 그대로 보여 준다.
ROLE_KO = {
    "Producer": "프로듀서", "Co-Producer": "공동 프로듀서", "Additional Production": "추가 프로덕션",
    "Executive Producer": "총괄 프로듀서", "Programmer": "프로그래밍", "Drum Programmer": "드럼 프로그래밍",
    "Additional Arranger": "추가 편곡", "Arranger": "편곡", "Writer": "작가", "Composer": "작곡", "Lyricist": "작사",
    "Recorded At": "녹음 장소", "Recording Engineer": "레코딩 엔지니어", "Engineer": "엔지니어",
    "Engineered At": "엔지니어링 장소", "Mixing Engineer": "믹싱 엔지니어", "Mixed At": "믹싱 장소",
    "Mastering Engineer": "마스터링 엔지니어", "Mastered At": "마스터링 장소", "Label": "레이블", "Artwork": "아트워크",
    "Vocals": "보컬", "Additional Vocals": "추가 보컬", "Background Vocals": "백그라운드 보컬", "Vocal Samples": "보컬 샘플",
    "Keyboards": "키보드", "Guitar": "기타", "Electric Guitar": "일렉트릭 기타", "Bass": "베이스", "Bass Guitar": "베이스 기타",
    "Drums": "드럼", "Synthesizer": "신시사이저", "Turntables": "턴테이블", "Scratches": "스크래치",
    "Instrumentation": "악기 연주", "Piano": "피아노", "Strings": "현악", "Horns": "브라스", "Percussion": "퍼커션",
}


def role_ko(role):
    return ROLE_KO.get(role, role)


def translate(texts, cfg):
    """영어 해설 여러 개를 한국어로. 같은 글은 data/cache/llm/behind_ko/에 캐시된 번역을 쓴다."""
    chat = get_chat(cfg)
    return [call_json(chat, TRANSLATE_SYSTEM, t, "behind_ko").get("ko") or t if t else t for t in texts]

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
