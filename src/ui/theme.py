"""화면 디자인: 선택 곡 앨범아트를 블러 처리한 배경, 앨범아트 히어로, 유리 질감 카드.

Streamlit 기본 위젯은 그대로 쓰고 CSS로 감싼다. 색은 Genius가 앨범아트에서 뽑아 둔 대표 색을 강조색으로 쓴다.
"""
import re
from html import escape

DEFAULT_ACCENT = "#f5a524"


def _luminance(hex_color):
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def accent_of(colors):
    """어두운 배경 위에서 읽히는 밝기의 대표 색을 고른다."""
    for c in colors or []:
        if 0.35 <= _luminance(c) <= 0.95:
            return c
    return DEFAULT_ACCENT


CSS = """
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable.min.css');

:root { --accent: %(accent)s; --glass: rgba(14, 14, 20, .55); --glass-strong: rgba(10, 10, 14, .5);
        --line: rgba(255, 255, 255, .09); --muted: rgba(255, 255, 255, .62); }

/* 폰트는 상위에만 지정해 상속시킨다 (모든 요소에 걸면 Material 아이콘 글꼴까지 덮여 'check' 같은 글자가 보인다) */
html, body, [data-testid="stApp"], [data-testid="stMarkdownContainer"], .stButton button, input, textarea {
  font-family: 'Pretendard Variable', Pretendard, -apple-system, 'Segoe UI', sans-serif; }
html, body { background: #08080c; }
[data-testid="stApp"], [data-testid="stHeader"], [data-testid="stBottom"] > div,
[data-testid="stBottomBlockContainer"] { background: transparent !important; }

/* 블러 앨범아트 배경: 위젯 안에 두면 transform이 걸린 부모 기준으로 갇혀서 앱 최상위의 ::before/::after로 깐다 */
[data-testid="stApp"]::before { content: ""; position: fixed; inset: -10%%; z-index: 0; pointer-events: none;
  background: center / cover no-repeat url('%(art)s');
  filter: blur(64px) saturate(1.5) brightness(.85); transform: scale(1.1); }
[data-testid="stApp"]::after { content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
  background: radial-gradient(140%% 110%% at 45%% 10%%, rgba(8,8,12,.28), rgba(8,8,12,.5) 60%%, rgba(8,8,12,.72)); }
[data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] { background: transparent !important; }
[data-testid="stAppViewContainer"], [data-testid="stHeader"] { position: relative; z-index: 1; }
[data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 2.2rem; }

/* 사이드바 */
[data-testid="stSidebar"] > div:first-child { background: var(--glass-strong); backdrop-filter: blur(18px);
  border-right: 1px solid var(--line); }
/* 사이드바 위 빈 공간: 접기 버튼만 있는 60px 헤더를 흐름에서 빼 오른쪽 위에 띄우고, 브랜드가 바로 위에서 시작하게 */
[data-testid="stSidebarHeader"] { position: absolute; top: .55rem; right: .6rem; height: auto; min-height: 0;
  padding: 0; margin: 0; z-index: 2; }
[data-testid="stSidebarUserContent"] { padding-top: 1.1rem; }
.sl-brand { display:flex; align-items:center; gap:.55rem; font-weight:800; font-size:1.25rem; letter-spacing:-.02em; }
.sl-side-now { display:flex; gap:.7rem; align-items:center; padding:.6rem; margin:.4rem 0 .2rem;
  border:1px solid var(--line); border-radius:14px; background: rgba(255,255,255,.04); }
.sl-side-now img { width:52px; height:52px; border-radius:10px; object-fit:cover; }
.sl-side-now b { display:block; font-size:.92rem; line-height:1.25; }
.sl-side-now span { font-size:.78rem; color: var(--muted); }

/* 히어로 */
.sl-hero { display:flex; gap:2rem; align-items:flex-end; flex-wrap:wrap; margin: .2rem 0 1.6rem; }
.sl-cover { width: clamp(150px, 24vw, 260px); aspect-ratio:1; object-fit:cover; border-radius:18px;
  box-shadow: 0 30px 60px -18px rgba(0,0,0,.75), 0 0 0 1px rgba(255,255,255,.08); }
.sl-meta { flex: 1 1 320px; min-width: 0; }
.sl-eyebrow { display:inline-block; font-size:.72rem; font-weight:700; letter-spacing:.18em; color: var(--accent);
  text-transform: uppercase; padding:.18rem .6rem; border-radius:999px; background: rgba(0,0,0,.55); }
/* 밝은 앨범아트(흰 커버 등) 배경에서도 히어로 글자가 읽히게 */
.sl-title, .sl-artist, .sl-sub, .sl-label, .sl-note { text-shadow: 0 2px 14px rgba(0,0,0,.65), 0 1px 3px rgba(0,0,0,.5); }
[data-testid="InputInstructions"] { display: none; }
.sl-title { font-size: clamp(2rem, 5vw, 3.6rem); font-weight: 850; line-height: 1.02; letter-spacing: -.035em;
  margin:.35rem 0 .45rem; color:#fff; word-break: keep-all; }
.sl-artist { font-size: 1.15rem; font-weight: 650; color: #fff; }
.sl-sub { color: var(--muted); font-size: .93rem; margin-top:.2rem; }
.sl-row { display:flex; flex-wrap:wrap; gap:.4rem; align-items:center; margin-top:.75rem; }
.sl-label { font-size:.68rem; font-weight:700; letter-spacing:.14em; color: var(--muted); margin-right:.3rem; min-width:5.2rem; }
.sl-chip { display:inline-flex; align-items:center; gap:.35rem; padding:.28rem .7rem; border-radius:999px; font-size:.82rem;
  background: rgba(255,255,255,.07); border:1px solid var(--line); color:#fff; white-space:nowrap; }
.sl-chip.ok { border-color: color-mix(in srgb, var(--accent) 65%%, transparent);
  background: color-mix(in srgb, var(--accent) 16%%, transparent); }
.sl-chip img { width:20px; height:20px; border-radius:5px; object-fit:cover; margin-left:-.35rem; }
.sl-note { font-size:.75rem; color: var(--muted); margin-top:.45rem; }

/* 카드·채팅·입력: 유리 질감 */
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stLayoutWrapper"] > div[class*="border"],
div[data-testid="stVerticalBlock"][class*="Border"] {
  background: var(--glass); backdrop-filter: blur(14px); border-color: var(--line) !important; border-radius: 18px !important; }
[data-testid="stChatMessage"] { background: var(--glass); backdrop-filter: blur(14px); border:1px solid var(--line);
  border-radius: 18px; padding: 1rem 1.1rem; }
[data-testid="stChatInput"] { background: var(--glass-strong) !important; backdrop-filter: blur(16px);
  border:1px solid var(--line) !important; border-radius: 16px !important; }
[data-testid="stExpander"] details { background: rgba(255,255,255,.03); border:1px solid var(--line); border-radius: 12px; }
[data-testid="stForm"] { background: var(--glass); backdrop-filter: blur(14px); border:1px solid var(--line); border-radius: 18px; }
[data-testid="stStatusWidget"], [data-testid="stStatus"] details { border-radius: 12px; }

/* 버튼 */
.stButton > button p, .stLinkButton > a p { white-space: nowrap; }
.stButton > button, .stFormSubmitButton > button, .stLinkButton > a {
  border-radius: 999px !important; border:1px solid var(--line) !important; background: rgba(255,255,255,.06) !important; }
.stButton > button:hover, .stLinkButton > a:hover { border-color: var(--accent) !important; color: var(--accent) !important; }
.stButton > button[kind="primary"], .stFormSubmitButton > button { background: var(--accent) !important; color:#111 !important;
  border-color: var(--accent) !important; font-weight:700; }

/* 섹션 제목·관계 카드 */
/* 섹션 제목: 배경 블러와 겹쳐도 읽히게 어두운 띠 + 큰 흰 글씨 + 강조색 배지 (h3는 Streamlit이 크기를 덮어써 div로) */
.sl-section { display:flex; align-items:center; gap:.8rem; flex-wrap:wrap; margin: 2rem 0 1rem; padding: .8rem 1.1rem;
  border-radius: 16px; background: rgba(8, 8, 12, .72); backdrop-filter: blur(14px);
  border: 1px solid var(--line); border-left: 5px solid var(--accent); box-shadow: 0 12px 30px -16px rgba(0,0,0,.8); }
.sl-section .ic { display:grid; place-items:center; width:2.2rem; height:2.2rem; border-radius:50%%; flex:none;
  background: var(--accent); color:#111; font-size:1.2rem; font-weight:900; }
.sl-section .t { font-size: 1.45rem; font-weight: 800; letter-spacing: -.02em; color:#fff; line-height:1.2; }
.sl-section .cnt { font-size:.85rem; font-weight:700; padding:.15rem .6rem; border-radius:999px; color:#111; background:#fff; }
.sl-section .n { flex-basis:100%%; margin-left: 3rem; font-size:.92rem; color: rgba(255,255,255,.82); }
.sl-section.plain .n { margin-left: 0; }
.sl-rel { display:flex; gap:.85rem; align-items:center; }
.sl-rel img { width:64px; height:64px; border-radius:12px; object-fit:cover; flex:none;
  box-shadow: 0 10px 22px -10px rgba(0,0,0,.8); }
.sl-rel .ph { width:64px; height:64px; border-radius:12px; flex:none; background: rgba(255,255,255,.06);
  display:grid; place-items:center; font-size:1.4rem; }
.sl-rel b { display:block; font-size:1rem; line-height:1.25; color:#fff; }
.sl-rel small { color: var(--muted); font-size:.8rem; }
.sl-tags { display:flex; gap:.3rem; flex-wrap:wrap; margin-top:.35rem; }
.sl-tag { font-size:.7rem; padding:.12rem .5rem; border-radius:999px; background: rgba(255,255,255,.07);
  border:1px solid var(--line); color: var(--muted); }
.sl-tag.ok { color:#fff; border-color: color-mix(in srgb, var(--accent) 65%%, transparent);
  background: color-mix(in srgb, var(--accent) 18%%, transparent); }
.sl-center { display:flex; align-items:center; gap:1rem; padding:.9rem 1.1rem; margin:.6rem 0; border-radius:18px;
  background: color-mix(in srgb, var(--accent) 14%%, var(--glass)); border:1px solid color-mix(in srgb, var(--accent) 45%%, transparent); }
.sl-center img { width:56px; height:56px; border-radius:12px; object-fit:cover; }
.sl-center b { font-size:1.05rem; }
.sl-genres { font-size:.76rem; color: var(--muted); margin:.15rem 0 .25rem; }
"""


def inject(art_url, colors):
    """페이지마다 한 번: 강조색과 블러 배경."""
    style = CSS % {"accent": accent_of(colors), "art": escape(art_url or "", quote=True)}
    return f"<style>{style}</style>"


def _chip(text, ok=False, img=None):
    pic = f"<img src='{escape(img, quote=True)}' alt=''>" if img else ""
    return f"<span class='sl-chip{' ok' if ok else ''}'>{pic}{escape(text)}{' ✔' if ok else ''}</span>"


def hero(rec):
    year = rec.get("release_year") or "연도 미상"
    sub = " · ".join(escape(str(x)) for x in (rec.get("album") or "앨범 정보 없음", year, rec.get("genre")) if x)
    producers = "".join(_chip(p) for p in rec.get("producers", [])[:6]) or _chip("정보 없음")
    samples = "".join(_chip(f"{s['title']} — {s['artist']}", ok=bool(s.get("mb_verified")), img=s.get("art_url"))
                      for s in rec.get("samples", [])[:6]) or _chip("없음")
    note = ("<div class='sl-note'>✔ Genius와 MusicBrainz 모두에 기록된 샘플링</div>"
            if any(s.get("mb_verified") for s in rec.get("samples", [])) else "")
    cover = rec.get("art_url") or ""
    return f"""
<div class='sl-hero'>
  <img class='sl-cover' src='{escape(cover, quote=True)}' alt='앨범아트'>
  <div class='sl-meta'>
    <div class='sl-eyebrow'>Now exploring</div>
    <div class='sl-title'>{escape(rec['title'])}</div>
    <div class='sl-artist'>{escape(rec['artist'])}</div>
    <div class='sl-sub'>{sub}</div>
    <div class='sl-row'><span class='sl-label'>PRODUCED BY</span>{producers}</div>
    <div class='sl-row'><span class='sl-label'>SAMPLES</span>{samples}</div>
    {note}
  </div>
</div>"""


def side_now(rec):
    return (f"<div class='sl-side-now'><img src='{escape(rec.get('art_thumb') or rec.get('art_url') or '', quote=True)}' alt=''>"
            f"<div><b>{escape(rec['title'])}</b><span>{escape(rec['artist'])}</span></div></div>")


def brand():
    # LP판 아이콘: 검은 판 + 홈(groove) + 강조색 라벨 + 가운데 구멍 (움직이지 않는 정적 아이콘)
    lp = ("<svg class='sl-lp' width='26' height='26' viewBox='0 0 32 32' aria-hidden='true'>"
          "<circle cx='16' cy='16' r='15' fill='#0d0d12' stroke='rgba(255,255,255,.28)' stroke-width='1'/>"
          "<circle cx='16' cy='16' r='12.2' fill='none' stroke='rgba(255,255,255,.13)' stroke-width='.8'/>"
          "<circle cx='16' cy='16' r='9.8' fill='none' stroke='rgba(255,255,255,.13)' stroke-width='.8'/>"
          "<path d='M6.5 9.5 A12 12 0 0 1 13 4.6' fill='none' stroke='rgba(255,255,255,.35)' stroke-width='1.2' stroke-linecap='round'/>"
          "<circle cx='16' cy='16' r='5.6' style='fill: var(--accent)'/>"
          "<circle cx='16' cy='16' r='1.4' fill='#0d0d12'/></svg>")
    return f"<div class='sl-brand'>{lp}Crate Digger</div>"


def section(title, note="", icon=None, count=None):
    ic = f"<span class='ic'>{escape(icon)}</span>" if icon else ""
    cnt = f"<span class='cnt'>{count}곡</span>" if count is not None else ""
    n = f"<div class='n'>{escape(note)}</div>" if note else ""
    return f"<div class='sl-section{'' if icon else ' plain'}'>{ic}<span class='t'>{escape(title)}</span>{cnt}{n}</div>"


def relation_header(r):
    year = f" · {r['release_year']}" if r.get("release_year") else ""
    pic = (f"<img src='{escape(r['art_url'], quote=True)}' alt=''>" if r.get("art_url")
           else "<div class='ph'>♪</div>")
    tags = [f"<span class='sl-tag'>{escape(r['kind'])}</span>"]
    if r.get("mb_verified") and r.get("id"):
        tags.append("<span class='sl-tag ok'>✔ Genius·MusicBrainz</span>")
    genres = (f"<div class='sl-genres'>원곡 장르 · {escape(', '.join(r['genres']))}</div>" if r.get("genres") else "")
    return (f"<div class='sl-rel'>{pic}<div><b>{escape(r['title'])}</b>"
            f"<small>{escape(r['artist'])}{year}</small><div class='sl-tags'>{''.join(tags)}</div></div></div>{genres}")


def center_card(rec):
    return (f"<div class='sl-center'><img src='{escape(rec.get('art_thumb') or '', quote=True)}' alt=''>"
            f"<div><div class='sl-eyebrow'>선택한 곡</div><b>{escape(rec['title'])}</b> "
            f"<small style='color:var(--muted)'>· {escape(rec['artist'])}</small></div></div>")


LOADING_CSS = """
<style>
/* 이전 화면(흐리게 남는 stale 요소)은 숨겨 로딩 배너와 진행 상태만 보이게 한다 */
[data-testid="stMain"] [data-stale="true"],
[data-testid="stMain"] [data-testid="stLayoutWrapper"]:not(:has([data-stale="false"])) { display: none !important; }
.sl-loading { display:flex; gap:1.2rem; align-items:center; padding:1.2rem 1.4rem; margin: .4rem 0 1rem;
  border-radius: 20px; background: rgba(8,8,12,.78); backdrop-filter: blur(16px);
  border: 1px solid color-mix(in srgb, var(--accent) 60%, transparent); box-shadow: 0 18px 40px -18px rgba(0,0,0,.9); }
.sl-loading img { width:84px; height:84px; border-radius:14px; object-fit:cover; flex:none; }
.sl-loading .ph { width:84px; height:84px; border-radius:14px; flex:none; background: rgba(255,255,255,.08);
  display:grid; place-items:center; font-size:2rem; }
.sl-spin { width:2.4rem; height:2.4rem; border-radius:50%; flex:none; margin-left:auto;
  border:4px solid rgba(255,255,255,.15); border-top-color: var(--accent); animation: sl-spin 0.9s linear infinite; }
@keyframes sl-spin { to { transform: rotate(360deg); } }
.sl-loading .t { font-size:1.3rem; font-weight:800; color:#fff; line-height:1.3; }
.sl-loading .s { font-size:.92rem; color: rgba(255,255,255,.8); margin-top:.25rem; }
</style>
"""


def loading_banner(title, artist, art=None, what="문서를 수집하고 있어요"):
    pic = f"<img src='{escape(art, quote=True)}' alt=''>" if art else "<div class='ph'>♪</div>"
    return (LOADING_CSS + f"<div class='sl-loading'>{pic}<div><div class='t'>‘{escape(title)}’ {escape(what)}</div>"
            f"<div class='s'>{escape(artist)} · 보통 20~40초 걸립니다. 끝나면 이 곡 화면으로 자동으로 이동합니다.</div>"
            f"</div><div class='sl-spin'></div></div>")


def scroll_top():
    """버튼이 아래쪽에 있어도 진행 상태가 보이게 페이지를 맨 위로 올린다 (같은 출처 iframe에서 부모 문서를 스크롤)."""
    import streamlit.components.v1 as components
    components.html("""<script>
      const d = window.parent.document;
      for (const sel of ['[data-testid="stMain"]', '[data-testid="stAppViewContainer"]', 'section.main']) {
        const el = d.querySelector(sel); if (el) el.scrollTo({top: 0, behavior: 'smooth'});
      }
      window.parent.scrollTo({top: 0, behavior: 'smooth'});
    </script>""", height=0)


SIDEBAR_SEARCH_CSS = """
<style>
.sl-side-h { font-size: .95rem; font-weight: 800; color: #fff; margin: .2rem 0 .1rem; letter-spacing: -.01em; }
.sl-side-sub { font-size: .75rem; color: var(--muted); margin-bottom: .3rem; }
.sl-count { font-size:.8rem; color: var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-count b { color:#fff; }
/* 결과 한 줄: 줄 전체가 눌리는 버튼 (투명 st.button을 줄 위에 덮는다) */
.sl-mini { display:flex; gap:.65rem; align-items:center; min-width:0; padding:.45rem .5rem; border-radius:12px;
  transition: background .15s; }
.sl-mini img, .sl-mini .ph { width:44px; height:44px; border-radius:8px; object-fit:cover; flex:none; }
.sl-mini .ph { background: rgba(255,255,255,.08); display:grid; place-items:center; }
.sl-mini .tx { min-width:0; flex:1; }
.sl-mini b { display:block; font-size:.88rem; line-height:1.25; color:#fff; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-mini small { display:block; font-size:.74rem; color: var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-mini .why { font-size:.72rem; color: rgba(255,255,255,.72); line-height:1.35; margin-top:.15rem;
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.sl-mini .go { flex:none; color: var(--muted); font-size:1.2rem; line-height:1; }
.sl-mini.now { background: color-mix(in srgb, var(--accent) 14%, transparent); }
.sl-mini.now b, .sl-mini.now .go { color: var(--accent); }
[class*="st-key-res-"] { position: relative; gap: 0 !important; }
/* Streamlit 마크다운의 -16px 아래 여백 때문에 줄 아래쪽이 버튼에 덮이지 않아 0으로 */
[class*="st-key-res-"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-res-"]:hover .sl-mini { background: rgba(255,255,255,.07); }
[class*="st-key-res-"]:hover .sl-mini .go { color:#fff; }
[class*="st-key-res-"] [class*="st-key-pick-"] { position:absolute; inset:0; margin:0; z-index:2;
  width:100% !important; height:100% !important; max-width:none !important; }
[class*="st-key-res-"] [class*="st-key-pick-"] .stButton, [class*="st-key-res-"] [class*="st-key-pick-"] button {
  width:100% !important; height:100% !important; opacity:0; cursor:pointer; }
/* "지우기"는 결과 머리 줄 오른쪽 끝의 작은 글자 링크 */
.st-key-res-head { position: relative; gap: 0 !important; }
.st-key-res-head .sl-count { padding-right: 3.2rem; line-height: 1.6rem; }
[data-testid="stSidebar"] .st-key-res-head .st-key-clear-search { position: absolute; right: 0; top: 0; height: 1.6rem;
  width: auto; display: flex; align-items: center; margin: 0; }
[data-testid="stSidebar"] .st-key-clear-search button { padding: 0 !important; min-height: 0 !important; font-size: .78rem !important;
  color: var(--muted) !important; background: transparent !important; border: none !important; float: right; }
[data-testid="stSidebar"] .st-key-clear-search button:hover { color: var(--accent) !important; }
/* 사이드바 검색 폼: 본문용 유리 카드 스타일을 빼고 입력창·버튼을 같은 높이로 */
[data-testid="stSidebar"] [data-testid="stForm"] { background: transparent; border: none; padding: 0; backdrop-filter: none; }
[data-testid="stSidebar"] [data-testid="stForm"] input { height: 2.5rem; border-radius: 999px; }
[data-testid="stSidebar"] [data-testid="stForm"] [data-baseweb="input"] { border-radius: 999px; }
[data-testid="stSidebar"] .stFormSubmitButton button { height: 2.5rem; min-height: 2.5rem; width: 100%; padding: 0;
  background: var(--accent) !important; border-color: var(--accent) !important; color: #111 !important; }
</style>
"""


def sidebar_search_head():
    return (SIDEBAR_SEARCH_CSS + "<div class='sl-side-h'>조건으로 찾기</div>"
            "<div class='sl-side-sub'>예: Daft Punk를 샘플링한 곡</div>")


def result_count(condition, n, n_cands):
    return (f"<div class='sl-count' title='후보 {n_cands}곡 중 {n}곡'>"
            f"“{escape(condition)}” · <b>{n}곡</b></div>")


def mini_result(r, art, current=False):
    """사이드바 조건 탐색 결과 한 줄: 썸네일 + 곡명·아티스트 + 이유 2줄 (전문은 마우스를 올리면) + ›."""
    pic = f"<img src='{escape(art, quote=True)}' alt=''>" if art else "<div class='ph'>♪</div>"
    year = f" · {r['release_year']}" if r.get("release_year") else ""
    return (f"<div class='sl-mini{' now' if current else ''}' title='{escape(r['reason'], quote=True)}'>{pic}"
            f"<div class='tx'><b>{escape(r['title'])}</b><small>{escape(r['artist'])}{year}</small>"
            f"<div class='why'>{escape(r['reason'])}</div></div><span class='go'>›</span></div>")


# 표절·샘플링 루머 판정 배지: 답변 첫 줄이 "판정: 사실 / 거짓 / 문서로 확인 불가"이면 색 배지로 바꿔 보여 준다
_VERDICT_RE = re.compile(r"^\s*\**\s*판정\s*[:：]\s*\**\s*(사실|거짓|문서로\s*확인\s*불가|확인\s*불가)\s*\**\s*[.。]?\s*(?:\n|$)")
_VERDICTS = {
    "거짓": ("거짓", "주장이 근거와 맞지 않습니다", "#22c55e"),
    "사실": ("사실", "근거가 주장을 뒷받침합니다", "#ef4444"),
    "불가": ("문서로 확인 불가", "판단할 근거가 문서에 없습니다", "#9ca3af"),
}


def split_verdict(answer):
    """(배지 HTML 또는 '', 판정 줄을 뺀 답변)."""
    m = _VERDICT_RE.match(answer or "")
    if not m:
        return "", answer
    key = "불가" if "불가" in m.group(1) else m.group(1)
    label, desc, color = _VERDICTS[key]
    badge = (f"<div class='sl-verdict' style='--v:{color}'><span class='dot'></span>"
             f"<b>판정 · {escape(label)}</b><small>{escape(desc)}</small></div>")
    return VERDICT_CSS + badge, answer[m.end():].lstrip()


VERDICT_CSS = """
<style>
.sl-verdict { display:inline-flex; align-items:center; gap:.55rem; padding:.45rem .9rem; margin:.1rem 0 .55rem;
  border-radius:999px; border:1px solid color-mix(in srgb, var(--v) 70%, transparent);
  background: color-mix(in srgb, var(--v) 18%, rgba(8,8,12,.6)); }
.sl-verdict .dot { width:.65rem; height:.65rem; border-radius:50%; background: var(--v); flex:none; }
.sl-verdict b { color:#fff; font-size:.95rem; }
.sl-verdict small { color: rgba(255,255,255,.75); font-size:.8rem; }
</style>
"""
