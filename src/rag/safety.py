"""LLM 출력에서 가사 인용을 걷어내는 안전장치 (절대 규칙 1).

근거 문서(Genius 주석·위키)에 가사 구절이 섞여 있어 프롬프트로 금지해도 모델이 따옴표로 옮기는 경우가 있다.
곡명·원곡명·앨범명·문서 제목을 먼저 보호한 뒤, 남은 따옴표 안의 2단어 이상 구절은 가사로 보고 지운다.
"""
import re

REDACTED = "(가사 구절 생략)"
_QUOTE_RE = re.compile(r"(['\"‘“])([^'\"‘’“”\n]{2,200}?)(['\"’”])")
_INWORD_APOS = re.compile(r"(?<=[A-Za-z])['’](?=[A-Za-z])")  # I'm, don't 같은 단어 안 아포스트로피
_APOS_CLASS = "['’‘]"


def _title_pattern(title):
    # 모델이 ’ 대신 '를 쓰는 경우도 같은 제목으로 본다 (한 번에 치환해야 넣은 클래스가 다시 바뀌지 않는다)
    escaped = re.sub(r"\\?['’‘]", lambda _: _APOS_CLASS, re.escape(title))
    return re.compile(escaped, re.IGNORECASE)


def redact_lyrics(text, titles):
    """titles: 따옴표로 써도 되는 이름 목록 (곡명, 원곡명, 앨범명, 근거 문서 제목)."""
    protected = []

    def keep(m):
        protected.append(m.group(0))
        return f"\x00{len(protected) - 1}\x00"

    for title in sorted({t.strip() for t in titles if t and len(t.strip()) >= 2}, key=len, reverse=True):
        text = _title_pattern(title).sub(keep, text)
    text = _INWORD_APOS.sub(keep, text)

    def repl(m):
        inner = re.sub(r"\x00\d+\x00", "T", m.group(2)).strip()
        return m.group(0) if len(inner.split()) < 2 else REDACTED

    text = _QUOTE_RE.sub(repl, text)
    return re.sub(r"\x00(\d+)\x00", lambda m: protected[int(m.group(1))], text)


def titles_from_evidence(evidences):
    """근거 문서 제목 (예: 'Harder, Better, Faster, Stronger', 'I Got a Woman')."""
    out = []
    for e in evidences:
        title = e.get("title") or ""
        out.append(title)
        out.append(title.split(" — ")[0])  # 'Stronger by Kanye West — Genius 곡 설명' 앞부분
        out.append(re.sub(r"\s*\(.*?\)$", "", title))  # 'Stronger (Kanye West song)' → 'Stronger'
    return out
