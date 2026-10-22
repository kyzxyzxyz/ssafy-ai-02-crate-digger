"""Crate Digger — 샘플링 원곡 탐색 RAG 서비스 (Streamlit 진입점).

화면: 💬 대화(F2009) / 🌳 샘플 트리(F2010) / 🎬 제작 비하인드 · 크레딧, 사이드바 🔎 조건 탐색(F2011), 진행 상태·안내(F2012)
"""
import logging
import os
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from src.collect.http_cache import ApiError
from src.rag.llm import LLMError
from src.store.catalog import ADDED, SONGS, label, load_songs
from src.store.chroma_store import StoreError
from src.ui import theme

ROOT = Path(__file__).resolve().parent
VIEWS = ["💬 대화", "🌳 샘플 트리", "🎬 제작 비하인드 · 크레딧"]  # 조건 탐색은 사이드바
EXAMPLES = ["이 곡이 샘플링한 원곡은 뭐야?", "이 곡 프로듀서는 누구고 어떻게 만들어졌어?", "원곡의 어느 부분을 어떻게 가져다 썼어?"]

st.set_page_config(page_title="Crate Digger", page_icon="💿", layout="wide")


# ---------------- 준비: 키·색인 확인 (F2012) ----------------

def missing_keys():
    load_dotenv(ROOT / ".env")
    return {k: not os.getenv(k) for k in ("GMS_API_KEY", "GENIUS_ACCESS_TOKEN", "CONTACT_EMAIL")}


@st.cache_resource(show_spinner="검색 엔진 준비 중…")
def get_rag():
    from src.rag.graph import SongRag
    return SongRag()


@st.cache_data
def songs_snapshot(mtimes):
    return load_songs()


def catalog():
    mtimes = tuple(p.stat().st_mtime if p.exists() else 0 for p in (SONGS, ADDED))
    return songs_snapshot(mtimes)


log = logging.getLogger("crate_digger")


def friendly_error(e):
    """화면에는 안내 문구만 보여 주고(NF2004), 원인 추적용 traceback은 서버 콘솔에만 남긴다."""
    log.error("처리 중 오류", exc_info=e)
    if isinstance(e, (StoreError, LLMError, ApiError)):
        st.error(f"⚠️ {e}")
    else:
        st.error("⚠️ 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.")


keys = missing_keys()
if keys["GMS_API_KEY"]:
    st.error("⚠️ `.env`에 `GMS_API_KEY`가 없습니다. `.env.example`을 참고해 키를 넣은 뒤 앱을 다시 실행하세요.")
    st.stop()
if not SONGS.exists():
    st.warning("곡 목록이 없습니다. 먼저 `python scripts/collect_songs.py`를 실행하세요.")
    st.stop()
try:
    rag = get_rag()
    rag.check_index()
except StoreError as e:
    st.warning(f"📭 {e}")
    st.code("python scripts/index_song_meta.py\npython scripts/collect_docs.py\npython scripts/index_song_docs.py")
    st.stop()
except Exception as e:  # noqa: BLE001
    friendly_error(e)
    st.stop()

can_collect = not (keys["GENIUS_ACCESS_TOKEN"] or keys["CONTACT_EMAIL"])
songs = catalog()
ss = st.session_state
ss.setdefault("song_id", 525 if 525 in songs else next(iter(songs)))
ss.setdefault("view", VIEWS[0])
ss.setdefault("chats", {})          # song_id → [{"role", "content", "cited"}]  (곡별 대화 분리, F2009)
ss.setdefault("lineages", {})       # song_id → 샘플 트리 결과
ss.setdefault("search_result", None)       # {"condition", "results", "n_cands"}
ss.setdefault("pending_add", None)  # 샘플 트리에서 고른, 목록 밖 곡 id


def go_song(song_id, view=None):
    """on_click 콜백: 위젯이 그려지기 전에 상태를 바꿔야 해서 콜백으로 처리한다."""
    ss.song_id = song_id
    if view:
        ss.view = view


def request_add(song_id, title, artist, art=None):
    ss.pending_add = {"id": song_id, "title": title, "artist": artist, "art": art}


# ---------------- 공통 렌더링 ----------------

def render_evidence(cited, empty_note="답변에 인용된 근거가 없습니다."):
    """실제 인용된 근거만 제목·원문 출처·출처 유형과 함께 (F2008)."""
    if not cited:
        st.caption(f"ℹ️ {empty_note}")
        return
    with st.expander(f"📎 근거 {len(cited)}개", expanded=False):
        for e in cited:
            icon = "🗂️" if e["kind"] == "항목 메타데이터" else "📄"
            title = f"[{e['title']}]({e['url']})" if e.get("url") else e["title"]
            st.markdown(f"**[근거 {e['n']}]** {icon} `{e['kind']}` · {e['source']}  \n{title}")


def song_header(rec):
    st.markdown(theme.hero(rec), unsafe_allow_html=True)
    yt = rec.get("youtube_url")
    c1, c2, c3, _ = st.columns([1.4, 1, 1, 3])
    play = c1.toggle("▶ 여기서 듣기", key=f"play-{rec['id']}", disabled=not yt,
                     help=None if yt else "Genius에 등록된 YouTube 영상이 없습니다.")
    if yt:
        c2.link_button("YouTube", yt, width="stretch")
    c3.link_button("Genius", rec["url"], width="stretch")
    if play and yt:
        st.video(yt)


def _md(text):
    return text.replace("$", "\\$")  # Streamlit 마크다운은 $…$를 수식으로 바꾼다


def behind_panel(rec):
    """이미 수집한 Genius 곡 설명·아티스트 검증 주석과 크레딧 (새로 수집하지 않는다)."""
    from src.service.behind import load_behind
    b = load_behind(rec)
    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**곡 설명** · Genius")
            if b["about"]:
                st.markdown(_md(b["about"]))
            else:
                st.caption("Genius 곡 설명이 없습니다.")
        for v in b["verified"]:
            with st.container(border=True):
                link = f" · [원문]({v['url']})" if v.get("url") else ""
                st.markdown(f"**✔ {v['author']}** · 아티스트가 직접 쓴 설명 (Genius 검증){link}")
                st.markdown(_md(v["text"]))
        st.caption("Genius 원문을 그대로 보여 줍니다.")
    with right, st.container(border=True):
        st.markdown("**크레딧**")
        if not b["credits"]:
            st.caption("크레딧 정보가 없습니다.")
        for group, rows in b["credits"]:
            st.markdown(f"**{group}**")
            st.markdown("\n".join(f"- {role}: {_md(', '.join(names))}" for role, names in rows))


def run_collect(rec, add_id=None):
    """문서 수집·색인을 진행 상태와 함께 실행한다 (F2012). 끝나면 수집된 문서 제목을 세션에 남겨 다음 화면에 보여 준다."""
    from src.service.explore import add_song, collect_and_index
    started = time.monotonic()
    with st.status("문서 수집 시작", expanded=True) as status:
        def say(msg):
            status.update(label=msg)
            status.write(f"• {msg}")
        try:
            if add_id:
                rec, bundle = add_song(rag, add_id, progress=say)
            else:
                bundle = collect_and_index(rag, rec, progress=say)
        except Exception as e:  # noqa: BLE001
            status.update(label="문서 수집 실패", state="error")
            friendly_error(e)
            return None
        elapsed = round(time.monotonic() - started)
        status.update(label=f"문서 {len(bundle['docs'])}건 수집·색인 완료 · {elapsed}초", state="complete")
    ss.collect_log = {
        "song": rec["full_title"],
        "elapsed": elapsed,
        "titles": sorted({d["title"] for d in bundle["docs"] if d["source_type"] != "genius_annotation"}),
        "n_ann": sum(d["source_type"] == "genius_annotation" for d in bundle["docs"]),
    }
    return rec


def show_collect_log():
    log = ss.pop("collect_log", None)
    if log:
        st.success(f"‘{log['song']}’ 문서 수집·색인 완료 · {log['elapsed']}초 걸림")
        with st.expander("수집된 문서 보기"):
            st.markdown("\n".join(f"- {t}" for t in log["titles"]) + f"\n- Genius 주석 {log['n_ann']}건")


# 샘플 트리에서 목록 밖 원곡을 눌렀을 때: 곡 선택 위젯을 그리기 전에 즉석 수집하고 그 곡으로 이동한다
if ss.pending_add:
    # 샘플 트리 카드는 페이지 아래쪽에 있어서, 맨 위로 올리고 로딩 배너·알림을 띄워 진행 중임을 바로 알 수 있게 한다
    target, ss.pending_add = ss.pending_add, None
    _cur = songs[ss.song_id]
    st.markdown(theme.inject(target.get("art") or _cur.get("art_url"), _cur.get("art_colors")), unsafe_allow_html=True)
    theme.scroll_top()
    st.toast(f"‘{target['title']}’ 문서 수집을 시작했습니다. 화면 맨 위에서 진행 상황을 볼 수 있어요.", icon="⏳")
    banner = st.empty()
    banner.markdown(theme.loading_banner(target["title"], target["artist"], target.get("art")), unsafe_allow_html=True)
    new_rec = run_collect(None, add_id=target["id"])
    banner.empty()
    if new_rec:
        ss.song_id = new_rec["id"]
        ss.view = VIEWS[0]
        st.rerun()
    st.stop()


# ---------------- 사이드바: 곡 선택 (F2009) ----------------

# 선택 곡 앨범아트를 블러 처리한 배경과 강조색 (곡을 바꾸면 함께 바뀐다)
_now = songs[ss.song_id]
st.markdown(theme.inject(_now.get("art_url"), _now.get("art_colors")), unsafe_allow_html=True)

with st.sidebar:
    st.markdown(theme.brand(), unsafe_allow_html=True)
    st.caption("곡을 고르면 그 곡이 샘플링한 원곡과 제작 비하인드를 근거와 함께 보여 줍니다.")
    ids = sorted(songs, key=lambda i: (songs[i]["seed_artist"].lower(), songs[i]["title"].lower()))
    st.selectbox("곡 선택", ids, key="song_id", format_func=lambda i: label(songs[i]))
    st.markdown(theme.side_now(_now), unsafe_allow_html=True)
    st.divider()

    # ---- 🔎 조건 탐색 (F2011): 곡을 "고르는" 기능이라 곡 선택 옆에 둔다 ----
    from src.service.search import find_songs

    st.markdown(theme.sidebar_search_head(), unsafe_allow_html=True)
    with st.form("search", clear_on_submit=False, border=False):
        # 입력창과 검색 버튼을 한 줄에 (버튼이 아래에 크게 떨어져 있으면 어색하다)
        c_in, c_btn = st.columns([3, 1], gap="small", vertical_alignment="bottom")
        condition = c_in.text_input("조건", placeholder="조건을 입력하세요", label_visibility="collapsed")
        submitted = c_btn.form_submit_button("찾기", width="stretch")
    if submitted and condition.strip():
        # 진행 표시는 검색하는 동안만 (끝난 뒤 상태 상자가 남으면 결과 머리와 같은 정보가 두 번 보인다)
        with st.spinner("조건에 맞는 곡을 고르는 중…"):
            try:
                results, n_cands = find_songs(rag, condition.strip())
                ss.search_result = {"condition": condition.strip(), "results": results, "n_cands": n_cands}
            except Exception as e:  # noqa: BLE001
                friendly_error(e)
    if ss.search_result:
        res = ss.search_result
        with st.container(key="res-head"):  # "지우기"는 CSS로 이 줄 오른쪽 끝에 겹쳐 놓는다
            st.markdown(theme.result_count(res["condition"], len(res["results"]), res["n_cands"]), unsafe_allow_html=True)
            st.button("지우기", key="clear-search", type="tertiary", on_click=lambda: ss.update(search_result=None))
        if not res["results"]:
            st.caption("조건에 맞는 곡을 찾지 못했습니다. 아티스트 이름을 원어로 쓰거나 조건을 넓혀 보세요.")
        for r in res["results"]:
            # 줄 전체가 버튼: 컨테이너 key로 CSS를 걸어 투명 버튼을 줄 위에 덮는다 (theme.SIDEBAR_SEARCH_CSS)
            with st.container(key=f"res-{r['id']}"):
                st.markdown(theme.mini_result(r, (songs.get(r["id"]) or {}).get("art_thumb"),
                                              current=r["id"] == ss.song_id), unsafe_allow_html=True)
                st.button("열기", key=f"pick-{r['id']}", on_click=go_song, args=(r["id"], VIEWS[0]),
                          disabled=r["id"] not in songs, help=f"{r['title']} 대화로 이동")

    # ---- 맨 아래: 출처·관리 (자주 볼 일이 없다) ----
    st.divider()
    st.caption(f"곡 {len(songs)}개 · 출처: Genius API(비상업적 교육 목적), 위키백과(CC BY-SA 4.0), "
               "MusicBrainz(CC0). 가사는 수집하지 않습니다.")
    # 일반 사용자는 쓸 일이 거의 없는 관리 기능이라 접어 둔다 (설정·프롬프트를 바꾼 뒤 한 곡만 다시 반영할 때)
    with st.expander("⚙️ 관리"):
        if st.button("문서 새로고침 (관리용)", disabled=not can_collect, width="stretch",
                     help="이 곡의 위키백과·Genius·MusicBrainz 문서를 다시 수집해 색인합니다. "
                          "이미 수집한 검색어와 응답은 캐시를 써서 외부 호출이 다시 일어나지 않습니다."):
            ss.collect_now = True
        if not can_collect:
            st.caption("`.env`에 `GENIUS_ACCESS_TOKEN`, `CONTACT_EMAIL`이 없어 문서 수집 기능은 꺼져 있습니다.")

rec = songs[ss.song_id]

if ss.pop("collect_now", False):  # 사이드바 관리 메뉴의 문서 새로고침
    theme.scroll_top()
    st.toast(f"‘{rec['title']}’ 문서 새로고침을 시작했습니다.", icon="⏳")
    banner = st.empty()  # 끝나면 지워야 회전 아이콘이 남지 않는다
    banner.markdown(theme.loading_banner(rec["title"], rec["artist"], rec.get("art_thumb"), what="문서를 새로고침하고 있어요"),
                    unsafe_allow_html=True)
    run_collect(rec)
    banner.empty()
show_collect_log()

song_header(rec)
if ss.view not in VIEWS:  # 예전 세션에 남은 '조건 탐색' 값 등
    ss.view = VIEWS[0]
st.segmented_control("화면", VIEWS, key="view", label_visibility="collapsed")
view = ss.view or VIEWS[0]  # 선택을 해제하면 None이 되므로 대화 화면으로

# ---------------- 💬 대화 (F2009, F2006~F2008) ----------------

if view == VIEWS[0]:
    history = ss.chats.setdefault(rec["id"], [])
    for msg in history:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                st.markdown(msg["content"])
                render_evidence(msg["cited"])
            else:
                st.markdown(msg["content"])

    question = st.chat_input(f"{rec['title']}에 대해 물어보세요") or ss.pop("example_q", None)

    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            pairs = [(history[i]["content"], history[i + 1]["content"]) for i in range(0, len(history) - 1, 2)]
            result = {}
            slot = st.empty()  # 성공하면 진행 표시를 지우고, 실패할 때만 남긴다
            with slot.status("근거 검색 중…", expanded=False) as status:
                try:
                    for node, update in rag.stream(rec["id"], question, history=pairs):
                        result.update(update)
                        if node == "retrieve":
                            status.update(label=f"근거 {len(update['evidences'])}개 검색 완료 · 답변 생성 중…")
                except Exception as e:  # noqa: BLE001
                    status.update(label="답변 생성 실패", state="error")
                    friendly_error(e)
            if result.get("answer"):
                slot.empty()
                st.markdown(result["answer"])
                render_evidence(result["cited"])
                history += [{"role": "user", "content": question, "cited": []},
                            {"role": "assistant", "content": result["answer"], "cited": result["cited"]}]

    # 예시 질문은 화면을 오가도 계속 보이게 하고, 이 곡에서 이미 물어본 질문만 뺀다
    asked = {m["content"] for m in history if m["role"] == "user"}
    remaining = [ex for ex in EXAMPLES if ex not in asked]
    if remaining:
        st.caption("예시 질문")
        for col, ex in zip(st.columns(len(remaining)), remaining):
            col.button(ex, width="stretch", on_click=ss.__setitem__, args=("example_q", ex))

# ---------------- 🌳 샘플 트리 (F2010) ----------------

elif view == VIEWS[1]:
    from src.service.lineage import build_lineage
    from src.service.media import fill_youtube

    if rec["id"] not in ss.lineages:
        slot = st.empty()  # 성공하면 진행 표시를 지우고, 실패할 때만 남긴다
        with slot.status("샘플 트리 근거를 찾고 관계별 설명을 만드는 중…", expanded=False) as status:
            try:
                tree = build_lineage(rag, rec, songs)
                fill_youtube(tree["up"] + tree["down"], rag.cfg)  # 듣기 링크가 아직 없는 관계 곡만 Genius로 채운다
                ss.lineages[rec["id"]] = tree
            except Exception as e:  # noqa: BLE001
                status.update(label="샘플 트리 생성 실패", state="error")
                friendly_error(e)
        if rec["id"] in ss.lineages:
            slot.empty()
    lineage = ss.lineages.get(rec["id"])

    def relation_card(r):
        with st.container(border=True):
            st.markdown(theme.relation_header(r), unsafe_allow_html=True)
            st.markdown(r["how"])
            render_evidence(r["cited"], empty_note="이 관계를 설명하는 근거가 없습니다.")
            if r.get("youtube_url"):  # 원곡과 선택 곡을 번갈아 들으며 어디를 가져다 썼는지 비교
                if st.toggle("▶ 듣기", key=f"play-{rec['id']}-{r['key']}"):
                    st.video(r["youtube_url"])
            elif r["id"] is not None:
                st.caption("듣기 링크 없음")
            if r["id"] is not None and not r["in_catalog"]:
                # 사용자에게는 같은 "살펴보기"로 보이게 하고, 기다려야 하는 곡만 미리 알려 준다
                st.caption("⏳ 자료 수집 후 열림")
            c1, c2 = st.columns([3, 2])  # "이 곡 살펴보기 →"가 줄바꿈되지 않게 넓게
            if r["id"] is None:  # MusicBrainz에만 있는 관계: Genius 곡이 없어 탐색 불가
                c1.caption("Genius 기록 없음")
                c2.link_button("MusicBrainz", r["url"], width="stretch")
                return
            if r["in_catalog"]:
                c1.button("이 곡 살펴보기 →", key=f"go-{r['key']}", on_click=go_song, args=(r["id"],),
                          width="stretch")
            else:
                c1.button("이 곡 살펴보기 →", key=f"add-{r['key']}", on_click=request_add,
                          args=(r["id"], r["title"], r["artist"], r.get("art_url")),
                          disabled=not can_collect, width="stretch",
                          help="아직 색인되지 않은 곡이라 위키백과·Genius 자료를 모은 뒤 열립니다.")
            c2.link_button("Genius", r["url"], width="stretch")

    if lineage:
        st.markdown(theme.section("원곡", "이 곡이 샘플링·인터폴레이션한 곡", icon="↑", count=len(lineage["up"])),
                    unsafe_allow_html=True)
        if lineage["up"]:
            cols = st.columns(min(3, len(lineage["up"])))
            for i, r in enumerate(lineage["up"]):
                with cols[i % len(cols)]:
                    relation_card(r)
        else:
            st.caption("원곡 정보가 없습니다.")

        st.markdown(theme.center_card(rec), unsafe_allow_html=True)

        st.markdown(theme.section("이 곡을 샘플링한 곡", "쓰임새 설명이 있는 곡 먼저, 그다음 조회수 순", icon="↓",
                                  count=len(lineage["down"])), unsafe_allow_html=True)
        if lineage["down"]:
            cols = st.columns(min(3, len(lineage["down"])))
            for i, r in enumerate(lineage["down"]):
                with cols[i % len(cols)]:
                    relation_card(r)
        else:
            st.caption("Genius에 기록된, 이 곡을 샘플링한 주요 곡이 없습니다.")

# ---------------- 🎬 제작 비하인드 · 크레딧 ----------------

else:
    behind_panel(rec)
