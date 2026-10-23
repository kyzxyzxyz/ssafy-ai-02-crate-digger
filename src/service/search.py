"""F2011 조건 탐색: 자연어 조건 → song_meta 후보(키워드 일치 + 의미 검색) → LLM 선별 → 맞는 곡만.

임베딩 검색만으로는 "X를 샘플링한 곡"의 방향을 구분하지 못해(docs/song_meta_index.md),
조건의 고유명사로 텍스트 키워드 일치 후보를 먼저 모으고, 방향 판정은 선별 프롬프트에 맡긴다.
"""
import re

from src.rag.llm import call_json, get_chat
from src.service.prompts import SEARCH_PARSE_SYSTEM, SEARCH_SELECT_SYSTEM, SEARCH_SELECT_USER


def _decade_start(digits):
    """'90' → 1990, '00'·'10'·'20' → 2000·2010·2020, '1990' → 1990."""
    n = int(digits)
    if len(digits) == 4:
        return n
    return 1900 + n if n >= 30 else 2000 + n


def year_range(condition):
    """조건 글에서 발매 연도 범위 (lo, hi)를 읽는다. 없으면 None (어느 한쪽만 있으면 다른 쪽은 None).

    LLM 선별이 '90년대'에 1989년 곡을 넣는 경우가 있어(verify T16) 연도는 코드로 한 번 더 거른다.
    """
    c = condition.replace(" ", "")
    m = re.search(r"((?:19|20)\d{2})[~\-–](?:((?:19|20)\d{2}))", c)  # 1990~1999
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"((?:19|20)?\d0)(?:년대|s)", c, re.IGNORECASE)    # 90년대, 1990년대, 00년대, 90s
    if m:
        start = _decade_start(m.group(1))
        return start, start + 9
    m = re.search(r"((?:19|20)\d{2})년?(이후|부터|이상|후)", c)          # 2010년 이후
    if m:
        return int(m.group(1)), None
    m = re.search(r"((?:19|20)\d{2})년?(이전|까지|이하|전)", c)          # 2000년 이전
    if m:
        return None, int(m.group(1))
    m = re.search(r"((?:19|20)\d{2})년", c)                              # 1995년
    if m:
        return int(m.group(1)), int(m.group(1))
    return None


def _in_range(year, rng):
    if rng is None:
        return True
    if not year:  # 발매 연도를 모르면 조건을 확인할 수 없어 빼낸다 (선별 규칙 1과 같은 기준)
        return False
    lo, hi = rng
    return (lo is None or year >= lo) and (hi is None or year <= hi)


def _name_filter(names):
    """Chroma $contains는 대소문자를 구분하므로 표기 변형을 $or로 묶는다 (예: Mike Dean / MIKE DEAN)."""
    variants = []
    for n in names:
        for v in (n, n.upper(), n.title(), n.lower()):
            if v and {"$contains": v} not in variants:
                variants.append({"$contains": v})
    if not variants:
        return None
    return variants[0] if len(variants) == 1 else {"$or": variants}


def find_songs(rag, condition):
    """반환: (선별된 곡 [{id, reason, title, artist, release_year, sample_artists}], 후보 수)."""
    cfg = rag.cfg["search"]
    parsed = call_json(get_chat(rag.cfg), SEARCH_PARSE_SYSTEM, condition, "search_parse")
    names = [n for n in parsed.get("names", []) if isinstance(n, str) and n.strip()] if isinstance(parsed, dict) else []
    query = (parsed.get("query") if isinstance(parsed, dict) else None) or condition

    cands = {}
    where = _name_filter(names)
    if where:
        for d in rag.meta_store.similarity_search(query, k=cfg["candidate_k"], where_document=where):
            cands.setdefault(d.metadata["song_id"], d)
    for d in rag.meta_store.similarity_search(query, k=cfg["candidate_k"]):
        cands.setdefault(d.metadata["song_id"], d)
    cands = dict(list(cands.items())[: cfg["max_candidates"]])
    if not cands:
        return [], 0

    # 후보를 한 번에 넘기면 긴 목록에서 맞는 곡을 가끔 빠뜨려 묶음으로 나눠 선별한다
    items, size, picked = list(cands.items()), cfg["select_batch"], []
    for start in range(0, len(items), size):
        lines = "\n".join(f"[id {sid}] {d.page_content}" for sid, d in items[start:start + size])
        got = call_json(rag.chat, SEARCH_SELECT_SYSTEM,
                        SEARCH_SELECT_USER.format(condition=condition, candidates=lines), "search_select")
        picked += got if isinstance(got, list) else []
    out, seen = [], set()
    rng = year_range(condition)
    for p in picked:
        sid = p.get("id") if isinstance(p, dict) else None
        if sid in cands and sid not in seen:  # 후보에 없는 id(LLM이 지어낸 것)는 버린다
            seen.add(sid)
            m = cands[sid].metadata
            if not _in_range(m.get("release_year"), rng):  # 조건의 연도 범위 밖이면 LLM이 골랐어도 뺀다
                continue
            out.append({"id": sid, "reason": str(p.get("reason") or ""), "title": m["song_title"],
                        "artist": m["artist"], "release_year": m["release_year"],
                        "sample_artists": m["sample_artists"]})
    return out, len(cands)
