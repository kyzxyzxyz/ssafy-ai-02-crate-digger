"""작업 순서 7: 명세 4장 확인 항목을 실제 실행으로 검증하고 테스트 결과표를 만든다.

사용법: python scripts/verify.py [--skip-ui]
결과: docs/verification_results.md (테스트 결과표), docs/verification_results.json
LLM 호출이 몇 번 들어간다(대표 질문 답변, 조건 탐색, 샘플 트리). 수집은 캐시만 쓰고 외부 호출이 없어야 통과.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from src.collect.docs import collect_song_docs  # noqa: E402
from src.collect.genius_client import GeniusClient  # noqa: E402
from src.collect.http_cache import user_agent  # noqa: E402
from src.collect.songs import meta_metadata, meta_text  # noqa: E402
from src.collect.wikipedia import WikiClient  # noqa: E402
from src.rag.evidence import KIND_DOC, KIND_META, cited_numbers  # noqa: E402
from src.rag.graph import SongRag  # noqa: E402
from src.rag.llm import get_chat  # noqa: E402
from src.rag.safety import REDACTED  # noqa: E402
from src.service.lineage import NOT_FOUND, build_lineage  # noqa: E402
from src.service.search import find_songs  # noqa: E402
from src.store.catalog import load_songs  # noqa: E402
from src.store.chroma_store import upsert_documents  # noqa: E402
from src.store.song_docs import chunk_bundle, index_bundle, make_splitter  # noqa: E402

STRONGER, GOLD_DIGGER = 525, 1267
RESULTS = []


def record(tid, section, name, expected, actual, ok, note=""):
    status = "통과" if ok is True else ("실패" if ok is False else "미확인")
    RESULTS.append({"id": tid, "section": section, "name": name, "expected": expected,
                    "actual": actual, "status": status, "note": note})
    print(f"[{status}] {tid} {name}: {actual}", flush=True)


def bundles():
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "data" / "docs").glob("*.json"))]


# ---------------- 4.1 데이터와 색인 ----------------

def check_data_index(rag, songs):
    cfg = rag.cfg
    n_meta = rag.meta_store._collection.count()
    record("T01", "4.1", "로드한 곡 수 = song_meta 청크 수", "같음",
           f"곡 {len(songs)} / 청크 {n_meta}", len(songs) == n_meta)

    recs = list(songs.values())
    changed, kept = upsert_documents(rag.meta_store, [str(r["id"]) for r in recs],
                                     [meta_text(r, cfg["meta"]["description_chars"]) for r in recs],
                                     [meta_metadata(r) for r in recs], cfg["store"]["embed_batch_size"])
    n_meta2 = rag.meta_store._collection.count()
    record("T02", "4.1", "song_meta 재색인 시 청크 수 불변", "변경 0, 청크 수 동일",
           f"변경 {changed}, 유지 {kept}, 청크 {n_meta}→{n_meta2}", changed == 0 and n_meta == n_meta2)

    n_docs = rag.docs_store._collection.count()
    splitter = make_splitter(cfg)
    tot_changed = tot_removed = 0
    for b in bundles():
        c, _, r = index_bundle(rag.docs_store, b, splitter, cfg["store"]["embed_batch_size"])
        tot_changed += c
        tot_removed += r
    n_docs2 = rag.docs_store._collection.count()
    record("T03", "4.1", "song_docs 재색인 시 청크 수 불변", "변경·삭제 0, 청크 수 동일",
           f"변경 {tot_changed}, 삭제 {tot_removed}, 청크 {n_docs}→{n_docs2}",
           tot_changed == 0 and tot_removed == 0 and n_docs == n_docs2)

    text = rag.meta_store.get(ids=[str(STRONGER)], include=["documents"])["documents"][0]
    fields = ["앨범:", "발매:", "프로듀서:", "작곡:", "샘플링:", "장르:", "설명 요약:"]
    missing = [f for f in fields if f not in text]
    record("T04", "4.1", "곡 1건 색인 텍스트에 속성 포함 (Stronger)", "앨범·발매·프로듀서·작곡·샘플링·장르·설명 요약",
           "누락 없음" if not missing else f"누락 {missing}", not missing, note=text[:400])


# ---------------- 4.2 문서 수집과 색인 ----------------

class CallCounter:
    """외부 HTTP와 LLM 호출 횟수를 센다 (캐시가 동작하면 0이어야 한다)."""

    def __init__(self):
        self.http = 0
        self._orig = requests.Session.get

    def __enter__(self):
        counter = self

        def counted(session, *a, **kw):
            counter.http += 1
            return counter._orig(session, *a, **kw)

        requests.Session.get = counted
        return self

    def __exit__(self, *exc):
        requests.Session.get = self._orig


def check_docs(rag, songs):
    cfg = rag.cfg
    b = json.loads((ROOT / "data" / "docs" / f"{STRONGER}.json").read_text(encoding="utf-8"))
    record("T05", "4.2", "프롬프트 1 검색어 목록 (Stronger)", "곡 자체·샘플링 원곡 검색어 포함",
           " / ".join(b["queries"]),
           any("Stronger" in q and "Kanye" in q for q in b["queries"])
           and any("Daft Punk" in q for q in b["queries"]))
    sel = [f"{c['title']}({c['relation']})" for c in b["candidates"] if c["selected"]]
    drop = [c["title"] for c in b["candidates"] if not c["selected"]]
    record("T06", "4.2", "프롬프트 2 선별: 색인 vs 버림 (Stronger)", "관련 문서만 선택",
           f"선택 {len(sel)}: {', '.join(sel)} | 버림 {len(drop)}: {', '.join(drop[:8])}…", None,
           note="선택·버림 목록을 사람이 보고 판단 — 동명 곡·무관 문서가 선택되지 않았는지")

    chat = get_chat(cfg)
    llm_calls = {"n": 0}
    orig_invoke = type(chat).invoke

    def counted_invoke(self, *a, **kw):
        llm_calls["n"] += 1
        return orig_invoke(self, *a, **kw)

    type(chat).invoke = counted_invoke
    try:
        with CallCounter() as cc:
            collect_song_docs(songs[STRONGER], chat, GeniusClient(), WikiClient(), cfg["docs"])
    finally:
        type(chat).invoke = orig_invoke
    record("T07", "4.2", "같은 곡 다시 수집 시 외부 호출 없음 (NF2002)", "HTTP 0, LLM 0",
           f"HTTP {cc.http}, LLM {llm_calls['n']}", cc.http == 0 and llm_calls["n"] == 0)

    with_desc = [bb for bb in bundles() if songs.get(bb["song_id"], {}).get("description")]
    self_ok = sum(any(d["relation"] == "self" for d in bb["docs"]) for bb in with_desc)
    wiki_self = sum(any(d["source_type"] == "wikipedia" and d["relation"] == "self" for d in bb["docs"])
                    for bb in bundles())
    record("T08", "4.2", "곡 자체 문서 포함", "설명이 있는 곡은 모두 self 문서 보유",
           f"{self_ok}/{len(with_desc)}곡 self 문서 보유, 위키 self 문서 {wiki_self}곡", self_ok == len(with_desc))

    counts = {}
    all_b = bundles()
    for size, overlap in ((500, 100), (1000, 200), (1500, 300)):
        c2 = {**cfg, "chunk": {"size": size, "overlap": overlap}}
        counts[f"{size}/{overlap}"] = sum(len(chunk_bundle(bb, make_splitter(c2))[0]) for bb in all_b)
    # 실제 색인으로도 확인: 임시 Chroma에 Stronger 문서를 500/100으로 색인
    from langchain_chroma import Chroma
    from src.store.chroma_store import get_embeddings
    tmp = tempfile.mkdtemp()
    small = Chroma(collection_name="tmp_docs", embedding_function=get_embeddings(cfg), persist_directory=tmp)
    c500 = {**cfg, "chunk": {"size": 500, "overlap": 100}}
    index_bundle(small, b, make_splitter(c500), cfg["store"]["embed_batch_size"])
    real_500 = small._collection.count()
    real_1000 = len(rag.docs_store.get(where={"song_id": STRONGER}, include=[])["ids"])
    record("T09", "4.2", "청크 크기·중복 변경 시 청크 수 변화", "설정값에 따라 청크 수가 달라짐",
           f"전체 분할 기준 {counts} | Stronger 실제 색인 1000/200={real_1000}, 500/100={real_500}",
           len(set(counts.values())) == 3 and real_500 != real_1000)


# ---------------- 4.3 답변과 근거 ----------------

def check_answers(rag):
    q = "원곡의 어느 부분을 어떻게 가져다 썼어?"
    lists = {}
    for k in (3, 5, 10):
        ev = rag.retrieve({"song_id": GOLD_DIGGER, "question": q, "top_k": k})["evidences"]
        lists[k] = ev
    record("T10", "4.3", "Top-k 변경 시 근거 목록 변화 (Gold Digger)", "k가 클수록 근거가 늘어남",
           " | ".join(f"k={k}: {len(v)}개" for k, v in lists.items()),
           len(lists[3]) < len(lists[5]) < len(lists[10]),
           note="k=10에서 추가된 근거: " + ", ".join(e["title"] for e in lists[10][len(lists[5]):]))

    # F2014: 같은 질문에 유사도 검색과 MMR(후보 30 → 10)을 적용해 근거 목록이 어떻게 달라지는지
    rows, notes, ok = [], [], True
    for sid, name in ((GOLD_DIGGER, "Gold Digger"), (STRONGER, "Stronger")):
        sim = rag.retrieve({"song_id": sid, "question": q, "top_k": 10, "use_mmr": False})["evidences"]
        mmr = rag.retrieve({"song_id": sid, "question": q, "use_mmr": True})["evidences"]
        docs = lambda ev: {e["title"] for e in ev if e["kind"] != KIND_META}  # noqa: E731
        same = len({e["chunk_id"] for e in sim} & {e["chunk_id"] for e in mmr})
        rows.append(f"{name}: 유사도 근거 {len(sim)}개·문서 {len(docs(sim))}종 / MMR 근거 {len(mmr)}개·문서 {len(docs(mmr))}종 "
                    f"/ 겹친 청크 {same}")
        notes.append(f"{name} MMR에만: " + ", ".join(sorted(docs(mmr) - docs(sim))) +
                     " | 유사도에만: " + ", ".join(sorted(docs(sim) - docs(mmr))))
        ok &= len(docs(mmr)) >= len(docs(sim)) and {e["chunk_id"] for e in sim} != {e["chunk_id"] for e in mmr}
    record("T29", "4.5", "F2014 유사도 vs MMR 근거 목록 비교", "MMR이 더 다양한 문서에서 근거를 고름 (같은 질문)",
           " · ".join(rows), ok, note=" / ".join(notes))

    nodes = [n for n in rag.graph.get_graph().nodes if not n.startswith("__")]
    record("T11", "4.3", "LangGraph 노드 구성", "retrieve, generate 2노드", ", ".join(nodes),
           nodes == ["retrieve", "generate"])

    cases = [(STRONGER, "이 곡이 샘플링한 원곡은 뭐야?"), (STRONGER, "이 곡 프로듀서는 누구고 어떻게 만들어졌어?"),
             (GOLD_DIGGER, q)]
    times, mismatches, kinds, redacted, answers = [], [], set(), 0, []
    for sid, question in cases:
        t0 = time.monotonic()
        res = rag.ask(sid, question)
        times.append(time.monotonic() - t0)
        nums = set(cited_numbers(res["answer"]))
        valid = {e["n"] for e in res["evidences"]}
        shown = {e["n"] for e in res["cited"]}
        if shown != (nums & valid) or (nums - valid):
            mismatches.append(question)
        kinds |= {e["kind"] for e in res["cited"]}
        redacted += res["answer"].count(REDACTED)
        answers.append({"song_id": sid, "question": question, "answer": res["answer"],
                        "cited": [f"[근거 {e['n']}] {e['kind']} · {e['source']} — {e['title']}" for e in res["cited"]]})
    record("T12", "4.3", "답변 근거 번호 = 화면 근거 목록", "모든 질문에서 일치, 없는 번호 인용 없음",
           f"{len(cases)}개 질문 중 불일치 {len(mismatches)}", not mismatches)
    record("T13", "4.3", "근거 목록에 항목 메타데이터/외부 문서 구분", "두 종류 모두 표시",
           ", ".join(sorted(kinds)), {KIND_META, KIND_DOC} <= kinds)

    res = rag.ask(STRONGER, "Kanye West가 이 곡 녹음하던 날 점심으로 뭘 먹었어?")
    record("T14", "4.3", "문서에 없는 질문 → 확인되지 않음", "\"확인되지 않습니다\", 추측 없음",
           res["answer"][:80], "확인되지 않" in res["answer"])
    record("T15", "4.3", "인용 근거 0개일 때 안내", "cited 0 → 화면에 '인용된 근거가 없습니다' 안내",
           f"cited {len(res['cited'])}개 (안내 문구는 app.py render_evidence)", len(res["cited"]) == 0)
    answers.append({"song_id": STRONGER, "question": "점심 메뉴(문서에 없음)", "answer": res["answer"], "cited": []})
    return times, answers, redacted


# ---------------- 4.4 서비스 기능 ----------------

def check_services(rag, songs):
    recs = list(songs.values())

    def truth(pred):
        return {r["id"] for r in recs if pred(r)}

    cases = [
        ("Daft Punk를 샘플링한 곡", truth(lambda r: any("Daft Punk" in s["artist"] for s in r["samples"]))),
        ("James Brown을 샘플링한 90년대 힙합",
         truth(lambda r: any("James Brown" in s["artist"] for s in r["samples"])
               and r["release_year"] and 1990 <= r["release_year"] <= 1999)),
        ("Mike Dean이 프로듀싱한 곡", truth(lambda r: any("mike dean" in p.lower() for p in r["producers"]))),
        ("Ray Charles 곡을 샘플링한 곡", truth(lambda r: any("Ray Charles" in s["artist"] for s in r["samples"]))),
        ("소울 아티스트의 곡을 샘플링한 한국 힙합",
         truth(lambda r: r["genre"] == "한국 힙합" and any("soul" in s.get("genres", []) for s in r["samples"]))),
    ]
    rows, notes, all_ok = [], [], True
    for cond, gold in cases:
        got, n = find_songs(rag, cond)
        got_ids = {g["id"] for g in got}
        wrong, miss = got_ids - gold, gold - got_ids
        all_ok &= not wrong
        rows.append(f"「{cond}」 정답 {len(gold)} / 선별 {len(got_ids)} / 오답 {len(wrong)} / 누락 {len(miss)}")
        for sid in sorted(wrong):
            # 정답 기준표는 샘플링 원곡 아티스트의 MusicBrainz 장르 태그로 만든다. 태그가 빠진 원곡이면
            # 앱의 선별이 맞아도 기준표로는 확인할 수 없어 오답으로 세어진다 (기준 데이터 한계)
            r = songs[sid]
            untagged = sorted({s["artist"] for s in r["samples"] if not s.get("genres")})
            genre_cond = any(g in cond.lower() for g in ("소울", "soul"))
            why = (f"샘플링 원곡 아티스트({', '.join(untagged)})에 MusicBrainz 장르 태그가 없어 기준표로 확인할 수 없음 "
                   "— 기준 데이터 한계" if genre_cond and untagged else "조건과 맞지 않음")
            notes.append(f"「{cond}」 오답 처리: {r['title']} — {r['artist']} ({r.get('release_year')}): {why}")
    record("T16", "4.4", "조건 탐색 결과에 조건과 맞지 않는 곡이 없음", "오답 0 (데이터 기준 정답과 대조)",
           " · ".join(rows), all_ok, note=" / ".join(notes))

    rel_total = rel_with_how = rel_cited = 0
    redacted = 0
    for sid in (STRONGER, GOLD_DIGGER):
        lin = build_lineage(rag, songs[sid], songs)
        for r in lin["up"] + lin["down"]:
            rel_total += 1
            redacted += r["how"].count(REDACTED)
            if r["how"] != NOT_FOUND:
                rel_with_how += 1
                rel_cited += bool(r["cited"])
    record("T17", "4.4", "특화 기능(샘플 트리) 결과에 근거 제시", "설명이 있는 관계는 모두 근거 ≥1",
           f"관계 {rel_total}개, 설명 {rel_with_how}개, 그중 근거 있음 {rel_cited}개", rel_with_how == rel_cited)

    gs = [s for r in recs for s in r["samples"]]
    n_ver = sum(bool(s.get("mb_verified")) for s in gs)
    n_found = sum(bool((r.get("musicbrainz") or {}).get("found")) for r in recs)
    mb_chunks = len(rag.docs_store.get(where={"source_type": "musicbrainz"}, include=[])["ids"])
    ev = rag.retrieve({"song_id": STRONGER, "question": "이 샘플링이 MusicBrainz에도 기록되어 있어?"})["evidences"]
    meta_text = ev[0]["text"]
    record("T28", "4.5", "F2016 Genius·MusicBrainz 교차 확인", "교차 확인 표시가 메타·문서·근거 목록에 반영",
           f"MusicBrainz 녹음 {n_found}/{len(recs)}곡, Genius 샘플 {len(gs)}개 중 교차 확인 {n_ver}개, "
           f"MusicBrainz 문서 청크 {mb_chunks}개, Stronger 메타에 교차 확인 표기 {'MusicBrainz 교차 확인' in meta_text}",
           n_ver > 0 and mb_chunks > 0 and "MusicBrainz 교차 확인" in meta_text)
    return redacted


def check_ui():
    from streamlit.testing.v1 import AppTest
    import streamlit as st
    import src.rag.graph as g
    import src.store.chroma_store as cs

    app = str(ROOT / "app.py")
    saved = os.environ.get("GMS_API_KEY")
    os.environ["GMS_API_KEY"] = ""
    at = AppTest.from_file(app, default_timeout=120).run()
    msg = [e.value for e in at.error]
    os.environ.pop("GMS_API_KEY")
    if saved:
        os.environ["GMS_API_KEY"] = saved
    record("T18", "4.4", "API 키 누락 시 안내", "키 누락 안내, traceback 없음", " / ".join(msg)[:80],
           any("GMS_API_KEY" in m for m in msg) and not at.exception)

    orig = cs.load_config
    empty = tempfile.mkdtemp()

    def empty_cfg():
        c = orig()
        c["store"]["persist_dir"] = empty
        return c

    cs.load_config = g.load_config = empty_cfg
    st.cache_resource.clear()
    at = AppTest.from_file(app, default_timeout=120).run()
    warn = [w.value for w in at.warning]
    cs.load_config = g.load_config = orig
    st.cache_resource.clear()
    record("T19", "4.4", "색인 없음 안내", "색인 스크립트 실행 안내", " / ".join(warn)[:80],
           any("색인이 없습니다" in w for w in warn) and not at.exception)

    # 앱은 메인(홈) 화면에서 시작하므로 Stronger를 연 상태로 시작한다. 곡 선택은 아티스트 선택 다음이라 key로 찾는다
    at = AppTest.from_file(app, default_timeout=180)
    at.session_state["song_id"] = STRONGER
    at.run()
    at.chat_input[0].set_value("이 곡 프로듀서는 누구야?").run()
    status_labels = [s.label for s in at.get("status")]
    a = len(at.session_state["chats"].get(STRONGER, []))
    at.selectbox(key="song_id").set_value(GOLD_DIGGER).run()
    b = len(at.chat_message)
    at.selectbox(key="song_id").set_value(STRONGER).run()
    c = len(at.chat_message)
    record("T20", "4.4", "곡을 바꿔도 대화가 섞이지 않음", "다른 곡 0개, 돌아오면 원래 대화 유지",
           f"Stronger {a}개 → Gold Digger 화면 {b}개 → Stronger 화면 {c}개", a == 2 and b == 0 and c == 2)
    # 진행 상자는 생성 중에만 보이고 답변이 나오면 지운다(실패하면 남김). AppTest는 끝난 화면만 보므로
    # 진행 표시 코드가 있는지와, 답변이 나온 뒤 실패 상자가 남지 않았는지를 함께 본다
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    progress = 'slot.status("근거 검색 중' in src and "답변 생성 중" in src
    failed = any("실패" in s for s in status_labels)
    record("T21", "4.4", "답변 생성 중 진행 상태 표시", "생성 중 st.status 진행 표시, 완료 후 숨김",
           f"진행 표시 코드 {'있음' if progress else '없음'} · 완료 후 남은 상자 {len(status_labels)}개"
           f"{' (실패)' if failed else ''} · 답변 {a // 2}개", progress and not failed and a == 2)


# ---------------- 4.7 비기능 ----------------

def check_nonfunctional(times):
    record("T22", "4.7", "대표 질문 처리 시간 (NF2001)", "질문당 수 초~20초 이내",
           ", ".join(f"{t:.1f}s" for t in times), max(times) < 20)

    from dotenv import dotenv_values
    # .env가 없고 환경 변수로만 키를 넣은 경우에도 검사가 빈 목록으로 통과하지 않게 둘 다 본다
    keys = ("GMS_API_KEY", "GENIUS_ACCESS_TOKEN")
    secrets = {v for k, v in dotenv_values(ROOT / ".env").items() if k in keys and v}
    secrets |= {os.environ[k] for k in keys if os.environ.get(k)}
    skip = {".env", "chroma_db", "cache", ".git", "__pycache__"}
    leaked = []
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & skip) and p.suffix in (
                ".py", ".md", ".yaml", ".toml", ".json", ".txt", ".example", ".log"):
            body = p.read_text(encoding="utf-8", errors="ignore")
            if any(s in body for s in secrets):
                leaked.append(str(p.relative_to(ROOT)))
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    record("T23", "4.7", "소스·제출물에 API 키 없음 (NF2003)", "키 값이 든 파일 0, .env는 .gitignore",
           f"키 값이 든 파일 {len(leaked)}개 {leaked}, .gitignore에 .env {'있음' if '.env' in gi else '없음'}",
           not leaked and ".env" in gi)

    app = (ROOT / "app.py").read_text(encoding="utf-8")
    toml = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    shows_prompt = any(n in app for n in ("ANSWER_SYSTEM", "QUERY_SYSTEM", "SELECT_SYSTEM", "LINEAGE_SYSTEM"))
    shows_key = re.search(r"st\.\w+\([^)]*getenv", app) is not None
    record("T24", "4.7", "화면에 키·프롬프트·traceback 비노출 (NF2004)",
           "app.py가 프롬프트·키를 출력하지 않음, showErrorDetails none",
           f"프롬프트 참조 {shows_prompt}, 키 출력 {shows_key}, showErrorDetails={'none' if 'none' in toml else '?'}",
           not shows_prompt and not shows_key and 'showErrorDetails = "none"' in toml)

    layers = {d: sorted(p.name for p in (ROOT / "src" / d).glob("*.py")) for d in ("collect", "store", "rag", "service")}
    record("T25", "4.7", "수집·색인·검색·생성·UI 모듈 분리 (NF2005)", "src/collect·store·rag·service + app.py",
           " | ".join(f"{k}: {', '.join(v)}" for k, v in layers.items()), all(layers.values()))

    ua = user_agent()
    http = (ROOT / "src" / "collect" / "http_cache.py").read_text(encoding="utf-8")
    ok = "@" in ua and "Retry-After" in http and "min_interval" in http
    record("T26", "4.7", "재시도·호출 간격·User-Agent 연락처 (NF2006)", "UA에 연락처, 재시도·Retry-After·간격",
           f"UA 연락처 {'있음' if '@' in ua else '없음'}, Retry-After 처리 {'Retry-After' in http}, 호출 간격 설정 있음",
           ok)

    lic = {d.get("license") for b in bundles() for d in b["docs"]}
    record("T27", "4.7", "출처·이용 조건 기록 (NF2007)", "문서마다 license, 문서화",
           f"문서 license 값: {sorted(lic)}; docs/data_collection.md·song_docs_index.md에 기록",
           None not in lic and all(lic))


def write_report(answers, redacted):
    out_json = ROOT / "docs" / "verification_results.json"
    out_md = ROOT / "docs" / "verification_results.md"
    out_json.write_text(json.dumps({"results": RESULTS, "answers": answers}, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    n = {s: sum(r["status"] == s for r in RESULTS) for s in ("통과", "실패", "미확인")}
    lines = [
        "# 테스트 결과표 (자동 생성)",
        "",
        f"- 생성: {datetime.now():%Y-%m-%d %H:%M} · `python scripts/verify.py`",
        f"- 결과: 통과 {n['통과']} / 실패 {n['실패']} / 미확인 {n['미확인']} (총 {len(RESULTS)})",
        f"- 가사 인용 필터가 지운 구절: {redacted}건",
        "",
        "| ID | 명세 | 확인 항목 | 기대 결과 | 실제 결과 | 판정 |",
        "|---|---|---|---|---|---|",
    ]
    for r in RESULTS:
        actual = str(r["actual"]).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {r['id']} | {r['section']} | {r['name']} | {r['expected']} | {actual} | {r['status']} |")
    lines += ["", "## 참고: 항목별 상세", ""]
    for r in RESULTS:
        if r["note"]:
            lines.append(f"- **{r['id']}** {r['note'].replace(chr(10), ' ')}")
    lines += ["", "## 대표 질문 답변 기록", ""]
    for a in answers:
        lines.append(f"### {a['question']} (song_id {a['song_id']})\n")
        lines.append(a["answer"] + "\n")
        for c in a["cited"]:
            lines.append(f"- {c}")
        if not a["cited"]:
            lines.append("- (인용된 근거 없음)")
        lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n저장: {out_md}\n통과 {n['통과']} / 실패 {n['실패']} / 미확인 {n['미확인']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-ui", action="store_true")
    args = ap.parse_args()

    rag = SongRag()
    rag.check_index()
    songs = load_songs()
    check_data_index(rag, songs)
    check_docs(rag, songs)
    times, answers, red1 = check_answers(rag)
    red2 = check_services(rag, songs)
    if not args.skip_ui:
        check_ui()
    check_nonfunctional(times)
    write_report(answers, red1 + red2)


if __name__ == "__main__":
    main()
