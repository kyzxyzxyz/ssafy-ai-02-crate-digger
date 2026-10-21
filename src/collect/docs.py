"""곡 1건의 외부 문서 수집: 검색어 추출(프롬프트 1) → 위키 검색 → 후보 선별(프롬프트 2) → 본문 수집.

Genius 문서(곡 설명, 샘플링 원곡 설명, 검증된 주석)는 곡 id로 바로 가져오므로 선별을 거치지 않는다.
"""
import re
from datetime import datetime, timezone

from src.collect.musicbrainz import LICENSE as MB_LICENSE
from src.collect.musicbrainz import mb_doc_text
from src.collect.songs import norm, same_title
from src.collect.wikipedia import focus_text
from src.rag.llm import call_json
from src.rag.prompts import QUERY_SYSTEM, QUERY_USER, SELECT_SYSTEM, SELECT_USER

LICENSES = {
    "genius_song": "Genius API 약관 (비상업적 교육 목적)",
    "genius_annotation": "Genius API 약관 (비상업적 교육 목적)",
    "wikipedia": "CC BY-SA 4.0",
    "musicbrainz": MB_LICENSE,
}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(text):
    return re.sub(r"[ \t\xa0]+", " ", (text or "")).strip()


def _samples_str(rec, n):
    return ", ".join(f"{s['title']} - {s['artist']}" for s in rec["samples"][:n]) or "없음"


def _doc(doc_id, title, url, source_type, relation, text, query="", verified=False, lang="en"):
    return {
        "doc_id": doc_id, "title": _clean(title), "url": url, "source_type": source_type,
        "relation": relation, "verified": verified, "query": query, "lang": lang,
        "license": LICENSES[source_type], "text": text.strip(), "collected_at": _now(),
    }


def is_korean(rec):
    return rec.get("language") == "ko" or "한국" in rec.get("genre", "")


# ---------- 프롬프트 1: 검색어 ----------

def forced_queries(rec, max_sample_docs):
    """곡 자체 문서와 샘플링 원곡 문서 검색어는 LLM 결과와 관계없이 항상 넣는다 (F2003)."""
    qs = [f"{rec['title']} {rec['artist']} song"]
    qs += [f"{s['title']} {s['artist']} song" for s in rec["samples"][:max_sample_docs]]
    return qs


def extract_queries(chat, rec, cfg):
    system = QUERY_SYSTEM.replace("{max_queries}", str(cfg["max_queries"]))
    user = QUERY_USER.format(full_title=rec["full_title"], album=rec["album"] or "정보 없음",
                             year=rec["release_year"] or "정보 없음",
                             producers=", ".join(rec["producers"]) or "정보 없음",
                             samples=_samples_str(rec, cfg["max_sample_docs"]))
    llm_qs = call_json(chat, system, user, "queries")
    llm_qs = [q for q in llm_qs if isinstance(q, str) and q.strip()] if isinstance(llm_qs, list) else []

    forced = forced_queries(rec, cfg["max_sample_docs"])
    out, seen = [], set()
    for q in forced + llm_qs:
        if norm(q) not in seen:
            seen.add(norm(q))
            out.append(q.strip())
    extra_room = max(cfg["max_queries"] - len(forced), 0)
    return out[: len(forced) + extra_room]


# ---------- 위키 후보 + 프롬프트 2: 선별 ----------

def gather_candidates(wiki, rec, queries, cfg):
    cands, seen = [], set()
    searches = [(q, "en") for q in queries]
    if is_korean(rec):
        ko_artist = re.findall(r"\(([^)]*[가-힣][^)]*)\)", rec["artist"])
        ko_title = re.sub(r"\s*\([^)]*\)", "", rec["title"]).strip() or rec["title"]
        searches.append((f"{ko_artist[0] if ko_artist else rec['artist']} {ko_title}", "ko"))
    for q, lang in searches:
        for c in wiki.search(q, lang=lang, limit=cfg["search_limit"]):
            key = (c["lang"], c["pageid"])
            if key not in seen:
                seen.add(key)
                cands.append({**c, "query": q})
    return cands


def looks_like_self(rec, cand):
    """제목이 곡명과 맞고 제목·요약에 아티스트가 나오면 곡 자체 문서로 본다."""
    artist_keys = {norm(re.sub(r"\s*\(.*?\)", "", rec["artist"]))} | set(map(norm, re.findall(r"\(([^)]*)\)", rec["artist"])))
    text = norm(cand["title"]) + norm(cand["summary"])
    return same_title(cand["title"], rec["title"]) and any(k and k in text for k in artist_keys)


def select_candidates(chat, rec, cands, cfg):
    if not cands:
        return {}
    lines = [f"[{i}] {c['title']} ({c['lang']}) — {c['summary'][:300]}" for i, c in enumerate(cands)]
    system = SELECT_SYSTEM.replace("{max_selected}", str(cfg["max_selected"]))
    user = SELECT_USER.format(full_title=rec["full_title"], album=rec["album"] or "정보 없음",
                              year=rec["release_year"] or "정보 없음",
                              samples=_samples_str(rec, cfg["max_sample_docs"]), candidates="\n".join(lines))
    picked = call_json(chat, system, user, "select")
    chosen = {}
    for p in picked if isinstance(picked, list) else []:
        if isinstance(p, dict) and isinstance(p.get("id"), int) and 0 <= p["id"] < len(cands):
            chosen[p["id"]] = p.get("relation") or "other"
    chosen = dict(list(chosen.items())[: cfg["max_selected"]])
    # LLM이 아티스트 문서 등을 self로 잘못 붙이면 길이 제한 없이 통째로 들어가므로, 제목이 곡명으로 시작할 때만 self 인정
    for i, relation in chosen.items():
        if relation == "self" and not same_title(cands[i]["title"], rec["title"]):
            chosen[i] = "artist" if norm(rec["artist"]).startswith(norm(cands[i]["title"])) else "other"
    # 곡 자체 문서는 선별 결과·개수 제한보다 우선 (F2004)
    for i, c in enumerate(cands):
        if looks_like_self(rec, c):
            chosen[i] = "self"
    return chosen


def wiki_docs(wiki, rec, cands, chosen, cfg):
    keywords = [rec["title"], rec["album"] or ""] + [s["title"] for s in rec["samples"]]
    docs = []
    for i, relation in chosen.items():
        c = cands[i]
        page = wiki.page_text(c["pageid"], lang=c["lang"])
        if not page or not page["text"]:
            continue
        if relation == "self":
            text = page["text"]  # 곡 자체 문서는 길이 제한 없이 전부
        elif relation == "sample":
            text = page["text"][: cfg["max_sample_chars"]]
        else:
            text = focus_text(page["text"], keywords, cfg["max_related_chars"])
        docs.append(_doc(f"wiki-{c['lang']}-{c['pageid']}", page["title"], page["url"], "wikipedia",
                         relation, text, query=c["query"], lang=c["lang"]))
    return docs


# ---------- Genius 문서 ----------

def _description_verified(song):
    anns = ((song.get("description_annotation") or {}).get("annotations")) or []
    return bool(anns and anns[0].get("verified"))


def _description(song):
    text = ((song.get("description") or {}).get("plain") or "").strip()
    return "" if text == "?" else text


def _verified_author(ann):
    """검증 주석의 작성자 이름 (검증 아티스트 → verified_by 순)."""
    for au in ann.get("authors") or []:
        user = au.get("user") or {}
        if user.get("role_for_display") == "verified_artist" and user.get("name"):
            return user["name"]
    return (ann.get("verified_by") or {}).get("name") or ""


def genius_docs(client, rec, cfg):
    docs = []
    song = client.song(rec["id"])
    if rec["description"]:
        docs.append(_doc(f"genius-song-{rec['id']}", f"{rec['full_title']} — Genius 곡 설명", rec["url"],
                         "genius_song", "self", rec["description"], verified=_description_verified(song)))

    # 관계 곡의 Genius 설명: 샘플 트리(F2010)에서 "어떻게 쓰였는지"의 근거가 된다
    related = [("sample", "샘플링 원곡", rec["samples"][: cfg["max_sample_docs"]]),
               ("interpolation", "인터폴레이션 원곡", rec["interpolates"][: cfg["max_interp_docs"]]),
               ("sampled_in", "이 곡을 샘플링한 곡", rec["sampled_in"][: cfg["max_sampled_in_docs"]])]
    for relation, label, items in related:
        for s in items:
            orig = client.song(s["id"])
            text = _description(orig)
            if text:
                docs.append(_doc(f"genius-song-{s['id']}", f"{orig['full_title']} — Genius 곡 설명 ({label})",
                                 orig["url"], "genius_song", relation, text, verified=_description_verified(orig)))

    mb_text = mb_doc_text(rec)
    if mb_text:
        mb = rec["musicbrainz"]
        docs.append(_doc(f"musicbrainz-{mb['mbid']}", f"{rec['full_title']} — MusicBrainz 샘플링 관계 교차 확인",
                         mb["url"], "musicbrainz", "self", mb_text))

    anns = []
    for ref in client.referents(rec["id"]):
        if ref.get("is_description") or ref.get("classification") not in ("accepted", "verified"):
            continue
        for a in ref.get("annotations") or []:
            body = ((a.get("body") or {}).get("plain") or "").strip()
            if len(body) >= cfg["min_annotation_chars"]:
                verified = bool(a.get("verified")) or ref.get("classification") == "verified"
                anns.append((a.get("votes_total") or 0, a["id"], body, verified, _verified_author(a) if verified else ""))
    anns.sort(reverse=True)
    for _, ann_id, body, verified, author in anns[: cfg["max_annotations"]]:
        if verified:
            # 검증 주석은 1인칭("I", "he called me")으로 쓰인 경우가 많아 누구의 말인지 본문 첫 줄에 밝힌다
            title = f"{rec['full_title']} — Genius 아티스트 검증 주석" + (f" ({author})" if author else "")
            body = (f"작성자: {author} (Genius 검증 아티스트, 본인 설명)\n" if author else "") + body
        else:
            title = f"{rec['full_title']} — Genius 커뮤니티 주석"
        docs.append(_doc(f"genius-ann-{ann_id}", title, f"https://genius.com/{ann_id}", "genius_annotation",
                         "self", body, verified=verified))
    return docs


def collect_song_docs(rec, chat, genius, wiki, cfg, progress=None):
    """progress(메시지): 화면 진행 상태 표시용 콜백 (F2012)."""
    say = progress or (lambda msg: None)
    say("검색어 추출 중 (프롬프트 1)")
    queries = extract_queries(chat, rec, cfg)
    say(f"위키백과 검색 중: {', '.join(queries)}")
    cands = gather_candidates(wiki, rec, queries, cfg)
    say(f"후보 {len(cands)}건 선별 중 (프롬프트 2)")
    chosen = select_candidates(chat, rec, cands, cfg)
    say("Genius·위키백과 본문 수집 중")
    docs, seen = [], set()
    # 같은 주석이 여러 referent에 붙어 있는 경우가 있어 doc_id로 중복 제거 (청크 ID 충돌 방지)
    for d in genius_docs(genius, rec, cfg) + wiki_docs(wiki, rec, cands, chosen, cfg):
        if d["doc_id"] not in seen:
            seen.add(d["doc_id"])
            docs.append(d)
    return {
        "song_id": rec["id"],
        "full_title": rec["full_title"],
        "queries": queries,
        "candidates": [{"title": c["title"], "url": c["url"], "query": c["query"], "lang": c["lang"],
                        "selected": i in chosen, "relation": chosen.get(i)} for i, c in enumerate(cands)],
        "docs": docs,
        "collected_at": _now(),
    }
