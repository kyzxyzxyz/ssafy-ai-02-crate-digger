"""Crate Digger — 샘플링 원곡 탐색 RAG 서비스 (Streamlit 진입점).

화면: 💬 대화(F2009) / 🌳 샘플 트리(F2010) / 🎬 제작 비하인드 · 크레딧, 사이드바 🔎 조건 탐색(F2011), 진행 상태·안내(F2012)
"""
import logging
import os
import random
import time
from pathlib import Path

import streamlit as st
from chromadb.errors import InternalError as ChromaInternalError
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


def _mtimes():
    return tuple(p.stat().st_mtime if p.exists() else 0 for p in (SONGS, ADDED))


def catalog():
    return songs_snapshot(_mtimes())


@st.cache_data
def home_snapshot(mtimes):
    from src.service.home import featured, most_sampled, stats
    songs = load_songs()
    return {"stats": stats(songs), "featured": featured(songs), "originals": most_sampled(songs)}


log = logging.getLogger("crate_digger")


def friendly_error(e):
    """화면에는 안내 문구만 보여 주고(NF2004), 원인 추적용 traceback은 서버 콘솔에만 남긴다."""
    log.error("처리 중 오류", exc_info=e)
    if isinstance(e, (StoreError, LLMError, ApiError)):
        st.error(f"⚠️ {e}")
    else:
        st.error("⚠️ 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.")


def with_fresh_index(fn):
    """fn(rag)를 실행하되, 앱을 켜 둔 채 색인 스크립트가 색인을 바꿔 메모리의 Chroma 색인이 낡았으면
    (InternalError: Error finding id) 검색 엔진을 다시 열고 한 번 더 시도한다.
    Chroma는 같은 폴더의 클라이언트를 프로세스 안에서 공유하므로, 새로 열기 전에 그 캐시부터 비워야 한다."""
    global rag
    try:
        return fn(rag)
    except ChromaInternalError as e:
        log.warning("색인이 바뀌어 검색 엔진을 다시 엽니다", exc_info=e)
        from chromadb.api.shared_system_client import SharedSystemClient
        get_rag.clear()
        SharedSystemClient.clear_system_cache()
        rag = get_rag()
        return fn(rag)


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
ss.setdefault("song_id", None)     # None이면 메인(홈) 화면
ss.setdefault("artist", None)      # 곡 대신 아티스트를 고르면 아티스트 화면 (곡을 고르면 지운다)
ss.setdefault("album", None)       # 아티스트 화면 대신 그 아티스트의 앨범 화면 (곡 머리의 앨범 제목을 누를 때)
ss.setdefault("producer", None)    # 곡 머리 PRODUCED BY 칩을 누르면 그 프로듀서 화면
ss.setdefault("history", [])       # 지나온 화면들 {"home"} / {"song": id} / {"artist", "album"} → 맨 위 '← 돌아가기'
ss.setdefault("view", VIEWS[0])
ss.setdefault("chats", {})          # song_id → [{"role", "content", "cited"}]  (곡별 대화 분리, F2009)
ss.setdefault("lineages", {})       # song_id → 샘플 트리 결과
ss.setdefault("search_result", None)       # {"condition", "results", "n_cands"}
ss.setdefault("pending_add", None)  # 샘플 트리에서 고른, 목록 밖 곡 id


def push_history(here):
    """앞으로 갈 때 지금 화면을 쌓는다 (같은 화면이 연달아 쌓이지 않게, 너무 길어지지 않게)."""
    if here and (not ss.history or ss.history[-1] != here):
        ss.history = (ss.history + [here])[-30:]


def go_song(song_id, view=None, back=None):
    """on_click 콜백: 위젯이 그려지기 전에 상태를 바꿔야 해서 콜백으로 처리한다.
    back은 곡을 연 화면 — {"home": True} / {"song": id} / {"artist", "album"} — 기록에 쌓여 '← 돌아가기'가 된다."""
    push_history(back)
    ss.song_id = song_id
    ss.producer = None
    if view:
        ss.view = view


def go_back(back):
    """'← 돌아가기': 기록에서 한 칸 꺼내 그 화면으로 (돌아간 화면에도 그 앞 기록의 돌아가기가 남는다)."""
    if ss.history and ss.history[-1] == back:
        ss.history = ss.history[:-1]
    if back.get("home"):
        go_home()
    elif back.get("song"):
        go_song(back["song"], VIEWS[0])
    elif back.get("producer"):
        go_producer(back["producer"])
    else:
        go_artist(back["artist"], back.get("album"))


def back_label(back):
    if back.get("home"):
        return "홈"
    if back.get("song"):
        return (songs.get(back["song"]) or {}).get("title")
    if back.get("producer"):
        return back["producer"]
    return back.get("album") or back.get("artist")


def go_home():
    ss.song_id = None
    ss.artist = None
    ss.album = None
    ss.producer = None
    ss.history = []  # 홈은 출발점이라 기록을 비운다


def go_artist(name, album=None, back=None):
    """아티스트 화면 (album이 있으면 앨범 화면). back은 연 화면 — 기록에 쌓여 '← 돌아가기'가 된다."""
    push_history(back)
    ss.song_id = None
    ss.artist = name
    ss.album = album
    ss.producer = None


def go_producer(name, back=None):
    """프로듀서 화면: 수집된 곡 중 이 사람이 프로듀싱한 곡 (곡 머리 PRODUCED BY 칩)."""
    push_history(back)
    ss.song_id = None
    ss.artist = None
    ss.album = None
    ss.producer = name


def render_back(default=None):
    """곡·아티스트·앨범 화면 맨 위의 '← 돌아가기' (바로 앞 화면으로). 기록이 없으면 default."""
    b = ss.history[-1] if ss.history else default
    if b and back_label(b):
        st.button(f"← {back_label(b)}", key="back-btn", on_click=go_back, args=(b,))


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
    owner = _owner[rec["id"]]
    render_back()  # 곡을 연 화면(홈·이전 곡·아티스트·앨범)으로
    here = {"song": rec["id"]}  # 여기서 연 아티스트·앨범 화면은 이 곡으로 돌아온다
    c_cover, c_meta = st.columns([1, 2.6], gap="large", vertical_alignment="bottom")
    c_cover.markdown(theme.hero_cover(rec), unsafe_allow_html=True)
    with c_meta:
        # 아티스트 이름과 앨범 이름은 글자처럼 보이는 버튼: 누르면 아티스트·앨범 화면 (theme.HERO_LINK_CSS)
        # 큰 글자는 곡 제목이라 버튼이 아니다
        album = rec.get("album")
        st.markdown(theme.hero_title(rec), unsafe_allow_html=True)
        st.button(rec["artist"], key="hero-artist", type="tertiary", on_click=go_artist, args=(owner, None, here),
                  help=f"{owner} 아티스트 화면으로")
        with st.container(horizontal=True, key="hero-sub"):
            if album:
                st.button(album, key="hero-album", type="tertiary", on_click=go_artist, args=(owner, album, here),
                          help=f"앨범 ‘{album}’ 화면으로")
            st.markdown(theme.hero_tail(rec, with_album=bool(album)), unsafe_allow_html=True)
        # PRODUCED BY 칩: 누르면 그 프로듀서가 참여한 곡 화면 (돌아가기는 이 곡으로)
        producers = rec.get("producers", [])[:6]
        with st.container(horizontal=True, key="hero-producers"):
            st.markdown(theme.PRODUCED_LABEL, unsafe_allow_html=True)
            if not producers:
                st.markdown(theme._chip("정보 없음"), unsafe_allow_html=True)
            for i, p in enumerate(producers):
                with st.container(key=f"prd-{i}", width="content"):
                    st.markdown(theme.producer_chip(p), unsafe_allow_html=True)
                    st.button("프로듀서", key=f"prdgo-{i}", on_click=go_producer, args=(p, here))
        # SAMPLES 칩: 목록에 있는 원곡은 바로 열고, 없는 원곡은 샘플 트리처럼 자료를 모은 뒤 연다 (돌아가기는 이 곡으로)
        samples = rec.get("samples", [])[:6]
        with st.container(horizontal=True, key="hero-samples"):
            st.markdown(theme.SAMPLES_LABEL, unsafe_allow_html=True)
            if not samples:
                st.markdown(theme._chip("없음"), unsafe_allow_html=True)
            for i, s in enumerate(samples):
                with st.container(key=f"smp-{i}", width="content"):  # 칩 길이만큼 (고정 폭이면 칩이 겹친다)
                    st.markdown(theme.sample_chip(s, s.get("id") in songs, can_collect), unsafe_allow_html=True)
                    if s.get("id") in songs:
                        st.button("열기", key=f"smpgo-{i}", on_click=go_song, args=(s["id"], VIEWS[0], here))
                    elif s.get("id") and can_collect:
                        st.button("수집", key=f"smpgo-{i}", on_click=request_add,
                                  args=(s["id"], s["title"], s["artist"], s.get("art_url")))
    yt = rec.get("youtube_url")
    with st.container(key="hero-controls"):
        c1, c2, c3, _ = st.columns([1.4, 1, 1, 3], vertical_alignment="center")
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
    from src.service.behind import load_behind, role_ko, translate
    b = load_behind(rec)
    ko = st.toggle("한국어로 보기", value=True, key="behind-ko",
                   help="Genius 영어 원문을 번역해 보여 줍니다. 한 번 번역한 글은 저장해 두고 다시 씁니다.")
    about, notes = b["about"], [v["text"] for v in b["verified"]]
    if ko and (about or notes):
        try:
            with st.spinner("번역 중…"):
                about, *notes = translate([about] + notes, rag.cfg)
        except Exception as e:  # noqa: BLE001
            friendly_error(e)
            st.caption("번역에 실패해 원문을 보여 줍니다.")
            about, notes = b["about"], [v["text"] for v in b["verified"]]
    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**곡 설명** · Genius")
            if about:
                st.markdown(_md(about))
            else:
                st.caption("Genius 곡 설명이 없습니다.")
        for v, text in zip(b["verified"], notes):
            with st.container(border=True):
                link = f" · [원문]({v['url']})" if v.get("url") else ""
                st.markdown(f"**✔ {v['author']}** · 아티스트가 직접 쓴 설명 (Genius 검증){link}")
                st.markdown(_md(text))
        st.caption("Genius 원문을 기계 번역했습니다. 이름·곡명과 인용된 가사는 원문 그대로 둡니다." if ko
                   else "Genius 원문을 그대로 보여 줍니다.")
    with right, st.container(border=True):
        st.markdown("**크레딧**")
        if not b["credits"]:
            st.caption("크레딧 정보가 없습니다.")
        for group, rows in b["credits"]:
            st.markdown(f"**{group}**")
            st.markdown("\n".join(f"- {role_ko(role) if ko else role}: {_md(', '.join(names))}" for role, names in rows))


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
    _cur = songs.get(ss.song_id) or {}
    st.markdown(theme.inject(target.get("art") or _cur.get("art_url"), _cur.get("art_colors")), unsafe_allow_html=True)
    theme.scroll_top()
    st.toast(f"‘{target['title']}’ 문서 수집을 시작했습니다. 화면 맨 위에서 진행 상황을 볼 수 있어요.", icon="⏳")
    banner = st.empty()
    banner.markdown(theme.loading_banner(target["title"], target["artist"], target.get("art")), unsafe_allow_html=True)
    new_rec = run_collect(None, add_id=target["id"])
    banner.empty()
    if new_rec:
        prev = ss.song_id  # 샘플 트리에서 즉석 수집해 연 곡은 원래 곡으로 돌아갈 수 있게
        ss.song_id = new_rec["id"]
        push_history({"song": prev} if prev else {"home": True})
        ss.view = VIEWS[0]
        st.rerun()
    st.stop()


# ---------------- 사이드바: 곡 선택 (F2009) ----------------

# 선택 곡 앨범아트를 블러 처리한 배경과 강조색 (곡을 바꾸면 함께 바뀐다). 홈에서는 첫 추천 곡의 앨범아트
if ss.song_id not in songs:
    ss.song_id = None
_now = songs.get(ss.song_id)
from src.service.artist import artist_page, song_artists
_owner = song_artists(songs)  # 곡 → 발매 아티스트 (수집 기준 아티스트가 아니다)
_artists = sorted(set(_owner.values()), key=str.lower)
if _now:
    # 곡이 열려 있으면 아티스트 선택은 그 곡을 발매한 아티스트 (홈·검색·샘플 트리에서 연 곡도 곡 목록이 맞게)
    ss.artist = _owner[_now["id"]]
elif ss.artist not in _artists:
    ss.artist = None
artist = artist_page(songs, ss.artist) if ss.artist else None
album = next((a for a in artist["albums"] if a["name"] == ss.album), None) if artist and not _now else None
if not album:
    ss.album = None
# 지금 보고 있는 화면: 여기서 곡을 열면 곡 머리의 '← 돌아가기'가 이 화면으로 돌아온다
from src.service.artist import producer_page
producer = producer_page(songs, ss.producer) if ss.producer and not _now and not artist else None
if producer is not None and not producer["groups"]:
    producer = None
if not producer:
    ss.producer = None
_here = ({"song": _now["id"]} if _now else {"producer": ss.producer} if producer
         else {"artist": ss.artist, "album": ss.album} if artist else {"home": True})
home = None if (_now or artist or producer) else home_snapshot(_mtimes())
if home:
    # 홈에 들어올 때마다 추천 곡 중 하나를 골라 LP판 라벨·배경에 쓴다. 홈에 머무는 동안은 그대로 두고
    # (사이드바 검색 등으로 다시 그려질 때 바뀌지 않게), 곡을 열면 지워서 다음에 홈에 오면 새로 고른다
    picks = [f["id"] for f in home["featured"]]
    if picks and ss.get("home_pick") not in picks:
        ss.home_pick = random.choice(picks)
else:
    ss.pop("home_pick", None)
# 아티스트 화면은 첫(가장 이른) 앨범에서 표지가 있는 곡
_artist_first = next((s["id"] for a in ([album] if album else artist["albums"]) for s in a["songs"] if s.get("art")),
                     None) if artist else None
_producer_first = next((s["id"] for g in producer["groups"] for s in g["songs"]), None) if producer else None
_bg = _now or songs.get(_artist_first) or songs.get(_producer_first) or songs.get(ss.get("home_pick")) or {}
st.markdown(theme.inject(_bg.get("art_url"), _bg.get("art_colors")), unsafe_allow_html=True)

with st.sidebar:
    # 로고 왼쪽 LP 아이콘이 홈 버튼: 투명 버튼을 아이콘 위에만 덮는다 (theme.brand의 CSS)
    with st.container(key="brand"):
        st.markdown(theme.brand(), unsafe_allow_html=True)
        st.button("홈", key="brand-home", on_click=go_home, help="홈으로")
    st.caption("곡을 고르면 그 곡이 샘플링한 원곡과 제작 비하인드를 근거와 함께 보여 줍니다.")
    # 아티스트를 먼저 고르면 곡 선택에는 그 아티스트 곡만 (발매 연도 순). 아티스트를 바꾸면 그 아티스트 화면으로
    st.selectbox("아티스트 선택", _artists, key="artist", index=None, placeholder="아티스트를 고르세요",
                 on_change=lambda b=_here: (push_history(b), ss.update(song_id=None, album=None, producer=None)))
    if ss.artist:
        ids = sorted((i for i in songs if _owner[i] == ss.artist),
                     key=lambda i: (songs[i].get("release_year") or 9999, songs[i]["title"].lower()))
    else:
        ids = sorted(songs, key=lambda i: (_owner[i].lower(), songs[i]["title"].lower()))
    # 아티스트를 고른 상태에서 곡을 고르면 그 아티스트(·앨범) 화면으로 돌아가는 버튼을 단다
    st.selectbox("곡 선택", ids, key="song_id", index=None,
                 placeholder=f"{ss.artist}의 곡을 고르세요" if ss.artist else "곡을 고르세요",
                 format_func=lambda i: label(songs[i]),
                 on_change=lambda b=_here: push_history(b))  # 곡을 고르기 직전 화면을 기록
    if _now:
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
                results, n_cands = with_fresh_index(lambda r: find_songs(r, condition.strip()))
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
                st.button("열기", key=f"pick-{r['id']}", on_click=go_song, args=(r["id"], VIEWS[0], _here),
                          disabled=r["id"] not in songs, help=f"{r['title']} 대화로 이동")

    # ---- 맨 아래: 출처·관리 (자주 볼 일이 없다) ----
    st.divider()
    # 현재 색인 건수 (F2002): 곡 메타데이터 컬렉션과 외부 문서 컬렉션의 청크 수
    try:
        _idx = f"색인 song_meta {rag.meta_store._collection.count():,}청크 · song_docs {rag.docs_store._collection.count():,}청크 · "
    except Exception:  # noqa: BLE001 — 건수 표시는 부가 정보라 실패해도 화면은 그대로
        _idx = ""
    st.caption(f"곡 {len(songs)}개 · {_idx}출처: Genius API(비상업적 교육 목적), 위키백과(CC BY-SA 4.0), "
               "MusicBrainz(CC0). 가사는 수집하지 않습니다.")
    # 일반 사용자는 쓸 일이 거의 없는 관리 기능이라 접어 둔다 (설정·프롬프트를 바꾼 뒤 한 곡만 다시 반영할 때)
    with st.expander("⚙️ 관리"):
        if st.button("문서 새로고침 (관리용)", disabled=not can_collect or _now is None, width="stretch",
                     help="이 곡의 위키백과·Genius·MusicBrainz 문서를 다시 수집해 색인합니다. "
                          "이미 수집한 검색어와 응답은 캐시를 써서 외부 호출이 다시 일어나지 않습니다."):
            ss.collect_now = True
        if not can_collect:
            st.caption("`.env`에 `GENIUS_ACCESS_TOKEN`, `CONTACT_EMAIL`이 없어 문서 수집 기능은 꺼져 있습니다.")


# ---------------- 🏠 메인(홈): 곡을 고르기 전 첫 화면 ----------------

def home_screen(home):
    # LP판 라벨은 배경과 같은 첫 추천 곡 앨범아트
    st.markdown(theme.home_hero(home["stats"], art=_bg.get("art_url")), unsafe_allow_html=True)
    st.markdown(theme.section("둘러보기 좋은 곡", "샘플 트리와 제작 비하인드 자료가 풍부한 곡 · 아티스트별 1곡",
                              icon="record", count=len(home["featured"])), unsafe_allow_html=True)
    cols = st.columns(4)
    # LP판에 올린 곡을 맨 앞에 두어 화면 위아래가 어울리게
    featured = sorted(home["featured"], key=lambda f: f["id"] != ss.get("home_pick"))
    for i, f in enumerate(featured):
        # 카드 전체가 버튼: 컨테이너 key로 CSS를 걸어 투명 버튼을 카드 위에 덮는다 (theme.HOME_CSS)
        with cols[i % 4], st.container(key=f"feat-{f['id']}"):
            st.markdown(theme.feat_card(f), unsafe_allow_html=True)
            st.button("열기", key=f"open-{f['id']}", on_click=go_song, args=(f["id"], VIEWS[0], {"home": True}))
    if home["originals"]:
        st.markdown(theme.section("여러 곡이 가져다 쓴 원곡", "목록의 곡 2개 이상이 샘플링한 원곡 · 곡을 누르면 이동",
                                  icon="branch", count=len(home["originals"])), unsafe_allow_html=True)
        cols = st.columns(3)
        for i, o in enumerate(home["originals"]):
            with cols[i % 3], st.container(border=True, key=f"orig-{i}"):
                st.markdown(theme.orig_card(o), unsafe_allow_html=True)
                for s in o["by"]:
                    # 줄 전체가 버튼: 컨테이너 key로 CSS를 걸어 투명 버튼을 줄 위에 덮는다 (theme.HOME_CSS)
                    with st.container(key=f"by-{i}-{s['id']}"):
                        st.markdown(theme.by_row(s), unsafe_allow_html=True)
                        st.button("열기", key=f"bygo-{i}-{s['id']}", on_click=go_song,
                                  args=(s["id"], VIEWS[0], {"home": True}))


# ---------------- 🎤 아티스트: 수집된 곡을 앨범별로 ----------------

def artist_screen(page):
    render_back()  # 이 아티스트 화면을 연 곳으로 (곡 머리의 아티스트 이름, 사이드바 아티스트 선택 직전 화면)
    st.markdown(theme.artist_hero(page, art=_bg.get("art_url")), unsafe_allow_html=True)

    def album_cards(cards, prefix):
        cols = st.columns(2)
        for i, a in enumerate(cards):
            with cols[i % 2], st.container(border=True, key=f"orig-{prefix}{i}"):
                # 앨범 머리(표지·이름)를 누르면 그 앨범 화면 (theme의 albhead CSS로 투명 버튼을 덮는다)
                with st.container(key=f"albhead-{prefix}{i}"):
                    st.markdown(theme.album_head(a, label=False), unsafe_allow_html=True)
                    # help 툴팁을 달면 버튼이 한 겹 더 감싸져 머리 전체를 덮지 못한다
                    st.button("앨범 열기", key=f"albgo-{prefix}{i}", on_click=go_artist,
                              args=(page["name"], a["name"], {"artist": page["name"], "album": None}))
                st.markdown(theme.BY_LABEL, unsafe_allow_html=True)
                for s in a["songs"]:
                    # 줄 전체가 버튼 (홈의 '여러 곡이 가져다 쓴 원곡'과 같은 방식, theme.HOME_CSS)
                    with st.container(key=f"by-{prefix}{i}-{s['id']}"):
                        st.markdown(theme.song_row(s), unsafe_allow_html=True)
                        st.button("열기", key=f"bygo-{prefix}{i}-{s['id']}", on_click=go_song,
                                  args=(s["id"], VIEWS[0], {"artist": page["name"], "album": None}))

    st.markdown(theme.section("앨범별 곡", "발매 연도 순 · 곡을 누르면 이동", icon="record",
                              count=page["stats"]["songs"]), unsafe_allow_html=True)
    album_cards(page["albums"], "a")


def album_screen(page, a):
    # 돌아가기 버튼은 곡 화면과 같이 맨 위에: 이 앨범을 연 곳(곡·아티스트 화면), 모르면 그 아티스트 화면
    render_back(default={"artist": page["name"], "album": None})
    st.markdown(theme.album_hero(a, page["name"], art=a.get("art")), unsafe_allow_html=True)
    st.markdown(theme.section("수록곡", "이 앱에 수집된 곡 · 곡을 누르면 이동", icon="record", count=len(a["songs"])),
                unsafe_allow_html=True)
    with st.container(border=True, key="orig-album"):
        for s in a["songs"]:
            with st.container(key=f"by-al-{s['id']}"):
                st.markdown(theme.song_row(s), unsafe_allow_html=True)
                st.button("열기", key=f"bygo-al-{s['id']}", on_click=go_song,
                          args=(s["id"], VIEWS[0], {"artist": page["name"], "album": a["name"]}))


def producer_screen(page):
    render_back()  # 이 화면을 연 곡으로
    st.markdown(theme.producer_hero(page, art=_bg.get("album_art_url") or _bg.get("art_url")), unsafe_allow_html=True)
    st.markdown(theme.section("아티스트별 곡", "곡이 많은 아티스트부터 · 아티스트나 곡을 누르면 이동", icon="record",
                              count=page["stats"]["songs"]), unsafe_allow_html=True)
    here = {"producer": page["name"]}
    cols = st.columns(2)
    for i, g in enumerate(page["groups"]):
        with cols[i % 2], st.container(border=True, key=f"orig-p{i}"):
            # 머리(발매 아티스트)를 누르면 그 아티스트 화면 (theme의 albhead CSS로 투명 버튼을 덮는다)
            with st.container(key=f"albhead-p{i}"):
                st.markdown(theme.album_head(g, label=False), unsafe_allow_html=True)
                st.button("아티스트 열기", key=f"albgo-p{i}", on_click=go_artist, args=(g["name"], None, here))
            st.markdown(theme.BY_LABEL, unsafe_allow_html=True)
            for s in g["songs"]:
                with st.container(key=f"by-p{i}-{s['id']}"):
                    st.markdown(theme.song_row(s), unsafe_allow_html=True)
                    st.button("열기", key=f"bygo-p{i}-{s['id']}", on_click=go_song, args=(s["id"], VIEWS[0], here))


if _now is None:
    if producer:
        producer_screen(producer)
    elif album:
        album_screen(artist, album)
    elif artist:
        artist_screen(artist)
    else:
        home_screen(home)
    st.stop()

rec = _now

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
                def answer(r):
                    result.clear()
                    for node, update in r.stream(rec["id"], question, history=pairs):
                        result.update(update)
                        if node == "retrieve":
                            status.update(label=f"근거 {len(update['evidences'])}개 검색 완료 · 답변 생성 중…")

                try:
                    with_fresh_index(answer)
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
    from src.service.lineage import build_lineage, date_reversed
    from src.service.media import fill_youtube

    if rec["id"] not in ss.lineages:
        slot = st.empty()  # 성공하면 진행 표시를 지우고, 실패할 때만 남긴다
        with slot.status("샘플 트리 근거를 찾고 관계별 설명을 만드는 중…", expanded=False) as status:
            try:
                tree = with_fresh_index(lambda r: build_lineage(r, rec, songs))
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
            flipped = date_reversed(rec, r)
            st.markdown(theme.relation_header(r, reversed_=flipped), unsafe_allow_html=True)
            if flipped:
                # Genius 관계를 그대로 쓰므로 지우지 않고 알려만 준다 (미발표 녹음이 나중에 발매된 경우도 있다)
                which = "이 원곡이 선택한 곡보다 늦게" if r["direction"] == "up" else "이 곡이 선택한 곡보다 먼저"
                st.caption(f"⚠️ {which} 발매됐습니다. 미발표 녹음이 나중에 공식 발매됐거나, "
                           "Genius에 관계 방향이 잘못 입력됐을 수 있습니다.")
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
                c1.button("이 곡 살펴보기 →", key=f"go-{r['key']}", on_click=go_song, args=(r["id"], None, {"song": rec["id"]}),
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
        st.caption(f"**샘플링** {theme.KIND_HELP['샘플링']} · **인터폴레이션** {theme.KIND_HELP['인터폴레이션']}")
        if lineage["up"]:
            cols = st.columns(min(3, len(lineage["up"])))
            for i, r in enumerate(lineage["up"]):
                with cols[i % len(cols)]:
                    relation_card(r)
        else:
            st.caption("원곡 정보가 없습니다.")

        st.markdown(theme.center_card(rec), unsafe_allow_html=True)

        st.markdown(theme.section("이 곡을 가져다 쓴 곡", "이 곡을 샘플링·인터폴레이션한 곡 · 쓰임새 설명이 있는 곡 먼저, 그다음 조회수 순",
                                  icon="↓", count=len(lineage["down"])), unsafe_allow_html=True)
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
