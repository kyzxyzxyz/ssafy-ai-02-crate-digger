"""위키백과(영어·한국어) 검색과 본문 수집. CC BY-SA, User-Agent에 연락처 포함 (NF2006)."""
import html
import re

from src.collect.http_cache import ROOT, CachedApiClient

CACHE_DIR = ROOT / "data" / "cache" / "wiki"

# 근거로 쓸 내용이 없는 꼬리 섹션 (표·참고문헌)
_DROP_SECTIONS = {
    "references", "external links", "see also", "notes", "further reading", "sources", "citations",
    "charts", "weekly charts", "year-end charts", "monthly charts", "certifications", "release history",
    "track listing", "track listings", "accolades", "awards and nominations",
    "각주", "외부 링크", "같이 보기", "참고 문헌", "차트", "음원 차트", "수상",
}


def _strip_tags(text):
    return html.unescape(re.sub(r"<[^>]+>", "", text or ""))


class WikiClient:
    def __init__(self, min_interval=0.3):
        self._clients = {}
        self.min_interval = min_interval

    def _client(self, lang):
        if lang not in self._clients:
            self._clients[lang] = CachedApiClient(f"https://{lang}.wikipedia.org", CACHE_DIR / lang,
                                                  min_interval=self.min_interval)
        return self._clients[lang]

    def search(self, query, lang="en", limit=5):
        """검색 결과의 제목과 요약(도입부 앞 3문장)을 한 번의 호출로 가져온다. 후보 선별(프롬프트 2)용."""
        data = self._client(lang).get("/w/api.php", action="query", generator="search", gsrsearch=query,
                                      gsrlimit=limit, prop="extracts", exintro=1, explaintext=1,
                                      exsentences=3, exlimit="max", format="json", formatversion=2)
        pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 99))
        return [{
            "lang": lang,
            "pageid": p["pageid"],
            "title": p["title"],
            "summary": _strip_tags(p.get("extract"))[:500],
            "url": f"https://{lang}.wikipedia.org/?curid={p['pageid']}",
        } for p in pages]

    def page_text(self, pageid, lang="en"):
        data = self._client(lang).get("/w/api.php", action="query", prop="extracts|info", explaintext=1,
                                      inprop="url", pageids=pageid, format="json", formatversion=2)
        pages = data.get("query", {}).get("pages", [])
        if not pages:
            return None
        p = pages[0]
        return {"title": p["title"], "url": p.get("fullurl") or f"https://{lang}.wikipedia.org/?curid={pageid}",
                "text": clean_extract(p.get("extract") or "")}


def split_sections(text):
    """plain extract를 [(섹션 제목, 본문)]으로 나눈다. 첫 항목은 도입부('')."""
    parts = re.split(r"\n(={2,6})\s*(.+?)\s*\1\n", "\n" + text)
    sections = [("", parts[0].strip())]
    for i in range(1, len(parts) - 2, 3):
        sections.append((parts[i + 1].strip(), parts[i + 2].strip()))
    return sections


def clean_extract(text):
    """꼬리 섹션(참고문헌·차트 등)을 버리고 섹션 제목을 남긴 본문으로 만든다."""
    kept = []
    for title, body in split_sections(text):
        if title.lower() in _DROP_SECTIONS or not body:
            continue
        kept.append(f"## {title}\n{body}" if title else body)
    return "\n\n".join(kept).strip()


def focus_text(text, keywords, max_chars):
    """관련 문서(아티스트·앨범 등)는 도입부 + 키워드가 나오는 문단만 남겨 max_chars로 자른다."""
    paras = [p for p in text.split("\n") if p.strip()]
    if not paras:
        return ""
    keys = [k.lower() for k in keywords if k and len(k) >= 3]
    out = [paras[0]]
    for p in paras[1:]:
        if any(k in p.lower() for k in keys):
            out.append(p)
    return "\n".join(out)[:max_chars].strip()
