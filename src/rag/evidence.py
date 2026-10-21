"""근거 묶음 만들기와 인용 근거 추출 (F2007 출처 유형 구분, F2008 인용 근거만 표시)."""
import re

KIND_META = "항목 메타데이터"
KIND_DOC = "외부 문서"

_CITE_RE = re.compile(r"\[근거\s*(\d+(?:\s*[,，]\s*\d+)*)\]")


def source_label(meta):
    """근거 화면에 붙일 출처 유형. Genius 주석은 공식 해설(아티스트 검증)과 커뮤니티 해석을 구분한다."""
    st = meta.get("source_type")
    if st == "song_meta":
        return "곡 메타데이터 (Genius·MusicBrainz)"
    if st == "genius_song":
        rel = {"sample": " (샘플링 원곡)", "interpolation": " (인터폴레이션 원곡)", "sampled_in": " (이 곡을 샘플링한 곡)"}
        return "Genius 곡 설명" + rel.get(meta.get("relation"), "")
    if st == "musicbrainz":
        return "MusicBrainz 교차 확인 (CC0)"
    if st == "genius_annotation":
        return "Genius 아티스트 검증 주석 (공식 해설)" if meta.get("verified") else "Genius 커뮤니티 주석 (커뮤니티 해석)"
    if st == "wikipedia":
        return "위키백과" + (" (한국어)" if meta.get("lang") == "ko" else "")
    return st or "외부 문서"


def strip_title_line(text):
    """song_docs 청크 앞의 '[문서 제목]' 줄을 뗀다."""
    return text.split("\n", 1)[1] if text.startswith("[") and "\n" in text else text


def make_evidence(chunk_id, text, meta, score=None):
    is_meta = meta.get("source_type") == "song_meta"
    return {
        "chunk_id": chunk_id,
        "kind": KIND_META if is_meta else KIND_DOC,
        "source": source_label(meta),
        "title": meta.get("song_title") + " — 곡 메타데이터" if is_meta else meta.get("doc_title"),
        "url": meta.get("url"),
        "relation": meta.get("relation", "self"),
        "verified": bool(meta.get("verified")),
        "text": text if is_meta else strip_title_line(text),
        "score": score,
    }


def _norm_text(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def merge_evidence(meta_items, doc_items):
    """메타 근거를 앞에 두고 병합한다. 같은 청크 ID나 같은 본문은 한 번만 남기고 1부터 번호를 매긴다."""
    out, seen_ids, seen_text = [], set(), set()
    for ev in meta_items + doc_items:
        key = _norm_text(ev["text"])
        if ev["chunk_id"] in seen_ids or key in seen_text:
            continue
        seen_ids.add(ev["chunk_id"])
        seen_text.add(key)
        out.append({**ev, "n": len(out) + 1})
    return out


def format_for_prompt(evidences):
    return "\n\n".join(f"[근거 {e['n']}] ({e['kind']} · {e['source']} · {e['title']})\n{e['text']}"
                       for e in evidences)


def cited_numbers(answer):
    nums = []
    for m in _CITE_RE.finditer(answer):
        for n in re.split(r"[,，]", m.group(1)):
            n = int(n.strip())
            if n not in nums:
                nums.append(n)
    return nums


def cited_evidence(answer, evidences):
    """답변 본문에 실제로 나온 [근거 N]만, 있는 번호만 골라 번호 순으로 돌려준다."""
    by_n = {e["n"]: e for e in evidences}
    return [by_n[n] for n in sorted(cited_numbers(answer)) if n in by_n]
