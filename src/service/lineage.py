"""F2010 특화 기능: 샘플 트리.

원곡 ↑ (이 곡이 샘플링·인터폴레이션한 곡) / 선택 곡 / ↓ (이 곡을 샘플링한 곡)을 한 단계씩 보여 주고,
관계마다 "어떻게 쓰였는지"를 색인된 문서만 근거로 설명한다. 샘플링 관계마다 Genius·MusicBrainz 교차 확인 여부도 붙인다.
"""
from src.rag.evidence import cited_evidence, format_for_prompt, make_evidence, merge_evidence
from src.rag.llm import call_json
from src.rag.safety import redact_lyrics, titles_from_evidence
from src.service.prompts import LINEAGE_SYSTEM, LINEAGE_USER
from src.store.catalog import related_titles

NOT_FOUND = "문서에서 확인되지 않습니다."
RELATION_ONLY = "관계만 확인되며"  # 프롬프트가 쓰임새 근거가 없을 때 쓰는 문구의 일부


def relations(rec):
    out = []
    # 같은 원곡이 samples와 interpolates에 함께 있으면(예: Gold Digger ← I've Got a Woman, POWER ← Afromerica)
    # 카드가 두 번 나오지 않게 한 관계로 합치고 종류를 둘 다 남긴다 (kinds: 화면 태그, kind: 프롬프트·안내 문구)
    up = {}
    for code, kind, items in (("s", "샘플링", rec["samples"]), ("i", "인터폴레이션", rec["interpolates"])):
        for s in items:
            if s["id"] in up:
                prev = up[s["id"]]
                prev["kinds"].append(kind)
                prev["kind"] = " · ".join(prev["kinds"])
                prev["key"] = f"up-si-{s['id']}"
                prev["mb_verified"] = bool(prev.get("mb_verified") or s.get("mb_verified"))
            else:
                up[s["id"]] = {**s, "key": f"up-{code}-{s['id']}", "direction": "up", "kind": kind, "kinds": [kind]}
    out += up.values()
    # ↓도 같은 곡이 샘플링·인터폴레이션에 모두 있으면 한 카드로 합친다
    down = {}
    for code, kind, items in (("d", "이 곡을 샘플링", rec.get("sampled_in", [])),
                              ("j", "이 곡을 인터폴레이션", rec.get("interpolated_by", []))):
        for s in items:
            if s["id"] in down:
                prev = down[s["id"]]
                prev["kinds"].append(kind)
                prev["kind"] = " · ".join(prev["kinds"])
                prev["key"] = f"down-dj-{s['id']}"
            else:
                down[s["id"]] = {**s, "key": f"down-{code}-{s['id']}", "direction": "down", "kind": kind, "kinds": [kind]}
    out += down.values()
    # Genius에는 없고 MusicBrainz에만 기록된 샘플링 (Genius 곡 id가 없어 탐색 버튼은 없다)
    for i, m in enumerate(rec.get("mb_only_samples", [])):
        out.append({"id": None, "title": m["title"], "artist": m["artist"], "url": m["url"], "release_year": None,
                    "key": f"up-m-{i}", "direction": "up", "kind": "샘플링 (MusicBrainz에만 기록)",
                    "kinds": ["샘플링 (MusicBrainz에만 기록)"], "mb_verified": True})
    return out


def date_reversed(rec, rel):
    """발매 연도가 관계 방향과 맞지 않으면 True: 원곡(↑)이 이 곡보다 늦게, 또는 이 곡을 샘플링한 곡(↓)이 이 곡보다 먼저 나온 경우.

    미발표 녹음이 나중에 공식 발매된 경우(Bad ← Sunset Driver)도 있어 관계를 지우지 않고 화면에 표시만 한다.
    연도만 비교하므로 같은 해는 역전으로 보지 않는다.
    """
    mine, theirs = rec.get("release_year"), rel.get("release_year")
    if not (mine and theirs):
        return False
    return theirs > mine if rel["direction"] == "up" else theirs < mine


def _query(rec, rel):
    if rel["direction"] == "up":
        return f"How {rec['title']} by {rec['artist']} samples {rel['title']} by {rel['artist']}"
    return f"How {rel['title']} by {rel['artist']} samples {rec['title']} by {rec['artist']}"


def _docs_by_id(rag, song_id, doc_id, limit=2):
    """이 곡 문서 중 특정 문서(관계 곡의 Genius 설명, MusicBrainz 교차 확인)의 청크를 검색 없이 가져온다."""
    got = rag.docs_store.get(where={"$and": [{"song_id": song_id}, {"doc_id": doc_id}]}, limit=limit,
                             include=["documents", "metadatas"])
    return [make_evidence(i, d, m) for i, d, m in zip(got["ids"], got["documents"], got["metadatas"])]


def _has_explanation(how):
    return how != NOT_FOUND and RELATION_ONLY not in how


def build_lineage(rag, rec, catalog):
    """반환: {"up": [관계...], "down": [관계...], "evidences": [...]}. 관계마다 how(설명)와 cited(인용 근거)."""
    k = rag.cfg["lineage"]["docs_per_relation"]
    rels = relations(rec)
    got = rag.meta_store.get(ids=[str(rec["id"])], include=["documents", "metadatas"])
    meta_items = [make_evidence(i, d, m) for i, d, m in zip(got["ids"], got["documents"], got["metadatas"])]
    mb = rec.get("musicbrainz") or {}
    if mb.get("mbid"):
        meta_items += _docs_by_id(rag, rec["id"], f"musicbrainz-{mb['mbid']}", limit=1)

    doc_items = []
    for rel in rels:
        if rel["id"] is not None:  # 관계 곡의 Genius 설명은 유사도와 상관없이 근거에 넣는다
            doc_items += _docs_by_id(rag, rec["id"], f"genius-song-{rel['id']}")
        q = _query(rec, rel)
        found = rag.docs_store.similarity_search(q, k=k, filter={"song_id": rec["id"]})
        if rel["id"] in catalog:  # 관계 곡도 색인되어 있으면 그 곡 문서에서도 찾는다
            found += rag.docs_store.similarity_search(q, k=2, filter={"song_id": rel["id"]})
        doc_items += [make_evidence(d.id, d.page_content, d.metadata) for d in found]
    evidences = merge_evidence(meta_items, doc_items)

    hows = {}
    if rels:
        def line(r):
            where = "원곡 ↑" if r["direction"] == "up" else "↓ 이 곡을 샘플링한 곡"
            check = " · Genius·MusicBrainz 교차 확인" if r.get("mb_verified") else ""
            return (f"- key: {r['key']} | {where} ({r['kind']}{check}) | {r['title']} - {r['artist']}"
                    f" ({r.get('release_year') or '연도 미상'})")
        user = LINEAGE_USER.format(song=rec["full_title"], relations="\n".join(line(r) for r in rels),
                                   evidence=format_for_prompt(evidences))
        result = call_json(rag.chat, LINEAGE_SYSTEM, user, "lineage")
        for item in result if isinstance(result, list) else []:
            if isinstance(item, dict) and item.get("key"):
                hows[item["key"]] = str(item.get("how") or "").strip()

    up, down = [], []
    titles = related_titles(rec) + titles_from_evidence(evidences)
    for rel in rels:
        how = redact_lyrics(hows.get(rel["key"]) or NOT_FOUND, titles)
        if how != NOT_FOUND and not cited_evidence(how, evidences):
            # 근거 번호 없는 설명은 짐작일 수 있어 화면에 내보내지 않는다 (메타 근거 [근거 1]은 관계 사실만 뒷받침)
            how = f"{rel['kind']} 관계만 확인되며 사용 방식은 문서에서 확인되지 않습니다.[근거 1]"
        entry = {**rel, "how": how, "cited": cited_evidence(how, evidences), "in_catalog": rel["id"] in catalog,
                 "explained": _has_explanation(how)}
        (up if rel["direction"] == "up" else down).append(entry)
    # 쓰임새 설명이 있는 관계를 먼저, 그다음 조회수 순
    down.sort(key=lambda e: (not e["explained"], -(e.get("pageviews") or 0)))
    up.sort(key=lambda e: not e["explained"])
    return {"up": up, "down": down, "evidences": evidences}
