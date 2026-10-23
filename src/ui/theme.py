"""화면 디자인: 선택 곡 앨범아트를 블러 처리한 배경, 앨범아트 히어로, 유리 질감 카드.

Streamlit 기본 위젯은 그대로 쓰고 CSS로 감싼다. 색은 Genius가 앨범아트에서 뽑아 둔 대표 색을 강조색으로 쓴다.
"""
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
.sl-brand { display:flex; align-items:center; gap:.7rem; font-weight:850; font-size:1.75rem; letter-spacing:-.03em;
  line-height:1.1; margin-bottom:.85rem; }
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

/* 버튼 (help 툴팁이 있으면 버튼이 한 겹 더 감싸져 '>'로는 안 잡혀서 자손 선택자로) */
.stButton button p, .stLinkButton a p { white-space: nowrap; }
.stButton button, .stFormSubmitButton button, .stLinkButton a {
  border-radius: 999px !important; border:1px solid var(--line) !important; background: rgba(255,255,255,.06) !important; }
.stButton button:hover, .stLinkButton a:hover { border-color: var(--accent) !important; color: var(--accent) !important; }
.stButton button[kind="primary"], .stFormSubmitButton button { background: var(--accent) !important; color:#111 !important;
  border-color: var(--accent) !important; font-weight:700; }

/* 화면 전환(대화·샘플 트리·비하인드): 다른 버튼과 같은 둥근 알약 모양, 선택된 것은 강조색 */
[data-testid="stButtonGroup"] [role="radiogroup"] { gap: .5rem; flex-wrap: wrap; }
[data-testid="stButtonGroup"] button[data-variant="segmented_control"] { border-radius: 999px !important;
  border: 1px solid var(--line) !important; background: rgba(255,255,255,.06) !important; color: #fff !important;
  padding: .45rem 1.1rem !important; margin: 0 !important; box-shadow: none !important; }
[data-testid="stButtonGroup"] button[data-variant="segmented_control"]:hover { border-color: var(--accent) !important;
  color: var(--accent) !important; }
[data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"] {
  background: var(--accent) !important; border-color: var(--accent) !important; color: #111 !important; font-weight: 700; }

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
.sl-tag.warn { color:#ffd08a; border-color: rgba(255, 176, 64, .55); background: rgba(255, 176, 64, .14); }
.sl-center { display:flex; align-items:center; gap:1rem; padding:.9rem 1.1rem; margin:.6rem 0; border-radius:18px;
  background: color-mix(in srgb, var(--accent) 14%%, var(--glass)); border:1px solid color-mix(in srgb, var(--accent) 45%%, transparent); }
.sl-center img { width:56px; height:56px; border-radius:12px; object-fit:cover; }
.sl-center b { font-size:1.05rem; }
/* 한글 라벨은 넓은 자간이 어색하고, 제목과 붙어 보여서 간격을 둔다 */
.sl-center .sl-eyebrow { letter-spacing:.04em; margin-right:.6rem; vertical-align: middle; }
.sl-genres { font-size:.76rem; color: var(--muted); margin:.15rem 0 .25rem; }
"""


def inject(art_url, colors):
    """페이지마다 한 번: 강조색과 블러 배경."""
    style = CSS % {"accent": accent_of(colors), "art": escape(art_url or "", quote=True)}
    return f"<style>{style}</style>"


def _chip(text, img=None):
    pic = f"<img src='{escape(img, quote=True)}' alt=''>" if img else ""
    return f"<span class='sl-chip'>{pic}{escape(text)}</span>"


# 곡 머리는 표지 / 제목 / (아티스트·앨범 버튼) / 연도·장르 / 프로듀서·샘플로 나눠 그린다.
# 아티스트 이름과 앨범 제목은 app.py에서 글자처럼 보이는 버튼으로 넣는다 (누르면 아티스트·앨범 화면)
HERO_LINK_CSS = """
<style>
.sl-cover-only { width: 100%; max-width: 260px; aspect-ratio:1; object-fit:cover; border-radius:18px; display:block;
  box-shadow: 0 30px 60px -18px rgba(0,0,0,.75), 0 0 0 1px rgba(255,255,255,.08); }
.st-key-hero-artist button, .st-key-hero-album button { background: transparent !important; border: none !important;
  padding: 0 !important; min-height: 0 !important; border-radius: 0 !important; box-shadow: none !important; }
.st-key-hero-artist button p { font-size: 1.15rem; font-weight: 650; color: #fff;
  text-shadow: 0 2px 14px rgba(0,0,0,.65), 0 1px 3px rgba(0,0,0,.5); }
.st-key-hero-album button p { font-size: .93rem; color: var(--muted); text-shadow: 0 1px 3px rgba(0,0,0,.5); }
.st-key-hero-artist button:hover p, .st-key-hero-album button:hover p { color: var(--accent); text-decoration: underline;
  text-underline-offset: 3px; }
/* 앨범 이름 버튼 뒤에 ' · 1993 · 힙합'을 붙여 한 줄로: 줄 높이를 맞추고 글자 기준선으로 정렬
   (가운데 정렬은 Streamlit 마크다운의 음수 아래 여백 때문에 앨범 이름이 위로 떠 보인다) */
.st-key-hero-sub { gap: .35rem !important; align-items: baseline !important; }
.st-key-hero-sub [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
.st-key-hero-sub [data-testid="stMarkdownContainer"] p { margin: 0; }
.st-key-hero-sub .sl-sub, .st-key-hero-album button p { margin: 0 !important; font-size: .93rem; line-height: 1.5 !important; }
/* PRODUCED BY·SAMPLES 줄: 칩마다 투명 버튼을 덮는다
   (프로듀서는 프로듀서 화면, 샘플은 목록에 있으면 열기·없으면 수집 후 열기) */
.st-key-hero-producers, .st-key-hero-samples { gap: .4rem !important; align-items: center; flex-wrap: wrap; margin-top: .75rem; }
.st-key-hero-producers [data-testid="stMarkdownContainer"], .st-key-hero-samples [data-testid="stMarkdownContainer"] {
  margin-bottom: 0 !important; }
.st-key-hero-producers [data-testid="stMarkdownContainer"] p, .st-key-hero-samples [data-testid="stMarkdownContainer"] p {
  margin: 0; }
[class*="st-key-smp-"], [class*="st-key-prd-"] { position: relative; gap: 0 !important; width: auto !important; flex: 0 0 auto; }
[class*="st-key-smp-"] .sl-chip.go, [class*="st-key-prd-"] .sl-chip.go { cursor: pointer; transition: border-color .15s, color .15s; }
[class*="st-key-smp-"]:hover .sl-chip.go, [class*="st-key-prd-"]:hover .sl-chip.go { border-color: var(--accent); color: var(--accent); }
[class*="st-key-smp-"] [class*="st-key-smpgo-"], [class*="st-key-prd-"] [class*="st-key-prdgo-"] {
  position: absolute; inset: 0; margin: 0; z-index: 2; width: 100% !important; height: 100% !important; max-width: none !important; }
[class*="st-key-smp-"] [class*="st-key-smpgo-"] .stButton,
[class*="st-key-smp-"] [class*="st-key-smpgo-"] .stButton div,
[class*="st-key-smp-"] [class*="st-key-smpgo-"] .stButton span,
[class*="st-key-smp-"] [class*="st-key-smpgo-"] button,
[class*="st-key-prd-"] [class*="st-key-prdgo-"] .stButton,
[class*="st-key-prd-"] [class*="st-key-prdgo-"] .stButton div,
[class*="st-key-prd-"] [class*="st-key-prdgo-"] .stButton span,
[class*="st-key-prd-"] [class*="st-key-prdgo-"] button {
  display: block !important; width: 100% !important; height: 100% !important; min-height: 0 !important;
  padding: 0 !important; opacity: 0; cursor: pointer; }
/* 듣기 토글·YouTube·Genius 줄: 머리와 간격을 두고 세로 가운데 정렬 */
.st-key-hero-controls { margin-top: 1.1rem; }
</style>
"""


def hero_cover(rec):
    # 곡 이미지는 싱글 표지인 경우가 많아 앨범 표지를 먼저 쓴다 (scripts/collect_album_art.py)
    art = rec.get("album_art_url") or rec.get("art_url") or ""
    return HERO_LINK_CSS + f"<img class='sl-cover-only' src='{escape(art, quote=True)}' alt='앨범아트'>"


def hero_title(rec):
    return f"<div class='sl-eyebrow'>Now exploring</div><div class='sl-title'>{escape(rec['title'])}</div>"


def hero_tail(rec, with_album=True):
    """앨범 이름 버튼 뒤에 이어지는 '· 1993 · 힙합' (앨범이 없으면 '앨범 정보 없음'부터)."""
    parts = ([] if with_album else ["앨범 정보 없음"]) + [str(rec.get("release_year") or "연도 미상"), rec.get("genre")]
    text = " · ".join(escape(p) for p in parts if p)
    return f"<div class='sl-sub'>{'· ' if with_album else ''}{text}</div>"


def hero_producers(rec):
    producers = "".join(_chip(p) for p in rec.get("producers", [])[:6]) or _chip("정보 없음")
    return f"<div class='sl-row'><span class='sl-label'>PRODUCED BY</span>{producers}</div>"


SAMPLES_LABEL = "<span class='sl-label'>SAMPLES</span>"
PRODUCED_LABEL = "<span class='sl-label'>PRODUCED BY</span>"


def producer_chip(name):
    """곡 머리 PRODUCED BY 칩. app.py가 투명 버튼을 덮어 누르면 프로듀서 화면으로 간다."""
    return f"<span class='sl-chip go' title='누르면 이 프로듀서가 참여한 곡 보기'>{escape(name)}</span>"


def sample_chip(s, in_catalog, can_collect=True):
    """곡 머리 SAMPLES 칩. app.py가 칩 위에 투명 버튼을 덮어, 목록에 있는 곡은 바로 열고 없는 곡은 수집한 뒤 연다."""
    pic = f"<img src='{escape(s['art_url'], quote=True)}' alt=''>" if s.get("art_url") else ""
    tip = ("누르면 이 곡으로 이동" if in_catalog else
           "누르면 자료를 모은 뒤 열립니다 (보통 20~40초)" if can_collect and s.get("id") else "")
    return (f"<span class='sl-chip{' go' if tip else ''}' title='{escape(tip, quote=True)}'>{pic}"
            f"{escape(s['title'])} — {escape(s['artist'])}</span>")


HOME_CSS = """
<style>
.sl-home { margin: .4rem 0 1.4rem; }
.sl-home-top { display:flex; gap:2.5rem; align-items:center; flex-wrap:wrap; }
.sl-home-text { flex: 1 1 420px; min-width:0; }
/* 턴테이블: 홈 꼭대기에서 LP판이 천천히 돈다. 판(홈·라벨)만 돌고 빛 반사·톤암은 고정이라 실제로 도는 것처럼 보인다 */
.sl-deck { position:relative; flex:none; width: clamp(200px, 25vw, 300px); aspect-ratio:1; margin: 1rem 2.6rem 0 0; }
.sl-vinyl { position:absolute; inset:0; border-radius:50%;
  background: repeating-radial-gradient(circle at 50% 50%, #0c0c10 0 1.6px, #19191f 1.6px 3.2px);
  box-shadow: 0 30px 60px -20px rgba(0,0,0,.9), 0 0 0 2px rgba(255,255,255,.05), inset 0 0 0 6px #08080b;
  animation: sl-lp-spin 5.5s linear infinite; }
.sl-vinyl .label { position:absolute; inset:32%; border-radius:50%; background:#222 center / cover no-repeat;
  box-shadow: 0 0 0 3px #0c0c10, 0 0 0 5px color-mix(in srgb, var(--accent) 70%, transparent); }
.sl-vinyl .label::after { content:""; position:absolute; inset:46%; border-radius:50%; background:#08080c;
  box-shadow: 0 0 0 2px rgba(255,255,255,.25); }
.sl-deck::after { content:""; position:absolute; inset:0; border-radius:50%; pointer-events:none;
  background: conic-gradient(from 20deg, transparent 0 8%, rgba(255,255,255,.13) 13%, transparent 20% 58%,
    rgba(255,255,255,.09) 63%, transparent 70% 100%); mix-blend-mode: screen; }
.sl-arm { position:absolute; inset:0; width:100%; height:100%; overflow:visible; pointer-events:none;
  filter: drop-shadow(0 8px 10px rgba(0,0,0,.6)); }
@keyframes sl-lp-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .sl-vinyl { animation: none; } }
@media (max-width: 640px) { .sl-deck { width: 180px; margin: 0 auto; } }
.sl-home .sl-title { font-size: clamp(2.4rem, 6vw, 4.2rem); }
.sl-home .lead { font-size: 1.08rem; color: rgba(255,255,255,.86); max-width: 46rem; line-height: 1.6; margin-top: .3rem;
  text-shadow: 0 2px 14px rgba(0,0,0,.65); }
.sl-stats { display:grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap:.7rem; margin-top: 1.3rem; }
.sl-stat { padding:.85rem 1rem; border-radius:16px; background: var(--glass); backdrop-filter: blur(14px); border:1px solid var(--line); }
.sl-stat b { display:block; font-size:1.7rem; font-weight:850; color:#fff; letter-spacing:-.02em; }
.sl-stat span { font-size:.8rem; color: var(--muted); }
.sl-how { display:grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap:.7rem; margin-top:.9rem; }
.sl-how div { padding:.8rem 1rem; border-radius:14px; background: rgba(255,255,255,.04); border:1px solid var(--line);
  font-size:.88rem; color: rgba(255,255,255,.82); line-height:1.5; }
.sl-how b { color: var(--accent); }
/* 둘러보기 카드: 카드 전체가 버튼 (투명 st.button을 카드 위에 덮는다) */
.sl-feat { padding:.7rem; border-radius:18px; background: var(--glass); backdrop-filter: blur(14px); border:1px solid var(--line);
  transition: border-color .15s, transform .15s; }
.sl-feat img { width:100%; aspect-ratio:1; object-fit:cover; border-radius:12px; display:block;
  box-shadow: 0 14px 30px -14px rgba(0,0,0,.85); }
.sl-feat b { display:block; margin-top:.6rem; font-size:1rem; color:#fff; line-height:1.25;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-feat small { display:block; font-size:.8rem; color: var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-feat .m { display:flex; gap:.3rem; flex-wrap:wrap; margin-top:.45rem; }
[class*="st-key-feat-"] { position: relative; }
[class*="st-key-feat-"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-feat-"]:hover .sl-feat { border-color: var(--accent); transform: translateY(-2px); }
[class*="st-key-feat-"] [class*="st-key-open-"] { position:absolute; inset:0; margin:0; z-index:2;
  width:100% !important; height:100% !important; max-width:none !important; }
[class*="st-key-feat-"] [class*="st-key-open-"] .stButton, [class*="st-key-feat-"] [class*="st-key-open-"] button {
  width:100% !important; height:100% !important; opacity:0; cursor:pointer; }
.sl-orig { display:flex; gap:.8rem; align-items:center; }
.sl-orig img, .sl-orig .ph { width:58px; height:58px; border-radius:10px; object-fit:cover; flex:none; }
.sl-orig .ph { background: rgba(255,255,255,.06); display:grid; place-items:center; font-size:1.3rem; }
.sl-orig b { display:block; font-size:.95rem; color:#fff; line-height:1.25; }
.sl-orig small { color: var(--muted); font-size:.78rem; }
.sl-orig .cnt { display:inline-block; margin-top:.25rem; font-size:.72rem; font-weight:700; padding:.1rem .5rem;
  border-radius:999px; color:#111; background: var(--accent); }
.sl-by-h { font-size:.7rem; font-weight:700; letter-spacing:.12em; color: var(--muted); margin:.7rem 0 .15rem;
  padding-top:.6rem; border-top:1px solid var(--line); }
/* 이 원곡을 샘플링한 곡 한 줄: 줄 전체가 버튼 (사이드바 검색 결과와 같은 방식) */
.sl-by { display:flex; gap:.6rem; align-items:center; padding:.35rem .4rem; border-radius:10px; transition: background .15s; }
.sl-by img, .sl-by .ph { width:34px; height:34px; border-radius:7px; object-fit:cover; flex:none; }
.sl-by .ph { background: rgba(255,255,255,.08); display:grid; place-items:center; font-size:.9rem; }
.sl-by .tx { min-width:0; flex:1; }
.sl-by b { display:block; font-size:.86rem; color:#fff; line-height:1.25; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-by small { display:block; font-size:.72rem; color: var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.sl-by .go { flex:none; color: var(--muted); font-size:1.1rem; }
[class*="st-key-by-"] { position: relative; gap: 0 !important; }
[class*="st-key-by-"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-by-"]:hover .sl-by { background: rgba(255,255,255,.07); }
[class*="st-key-by-"]:hover .sl-by .go { color: var(--accent); }
[class*="st-key-by-"] [class*="st-key-bygo-"] { position:absolute; inset:0; margin:0; z-index:2;
  width:100% !important; height:100% !important; max-width:none !important; }
[class*="st-key-by-"] [class*="st-key-bygo-"] .stButton, [class*="st-key-by-"] [class*="st-key-bygo-"] button {
  width:100% !important; height:100% !important; opacity:0; cursor:pointer; }
.sl-album img, .sl-album .ph { width:72px; height:72px; border-radius:12px; }
.sl-album b { font-size:1.05rem; }
/* 아티스트 화면 앨범 카드 머리: 누르면 앨범 화면 (투명 버튼을 머리 위에 덮는다) */
[class*="st-key-albhead-"] { position: relative; gap: 0 !important; }
[class*="st-key-albhead-"] [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[class*="st-key-albhead-"] .sl-album { border-radius: 12px; transition: background .15s; }
[class*="st-key-albhead-"]:hover .sl-album { background: rgba(255,255,255,.06); }
[class*="st-key-albhead-"]:hover .sl-album b { color: var(--accent); text-decoration: underline; text-underline-offset: 3px; }
[class*="st-key-albhead-"] [class*="st-key-albgo-"] { position:absolute; inset:0; margin:0; z-index:2;
  width:100% !important; height:100% !important; max-width:none !important; }
/* 버튼과 그 사이의 감싸는 요소(툴팁 등)까지 모두 늘려야 머리 전체가 눌린다 */
[class*="st-key-albhead-"] [class*="st-key-albgo-"] .stButton,
[class*="st-key-albhead-"] [class*="st-key-albgo-"] .stButton div,
[class*="st-key-albhead-"] [class*="st-key-albgo-"] .stButton span,
[class*="st-key-albhead-"] [class*="st-key-albgo-"] button {
  display:block !important; width:100% !important; height:100% !important; opacity:0; cursor:pointer; }
/* 원곡 카드들이 같은 줄에서 높이가 달라 보이지 않게 */
[class*="st-key-orig-"] { height: 100%; }
</style>
"""


def _turntable(art):
    """홈 오른쪽의 LP판: 라벨 자리에 대표 곡 앨범아트, 위에 고정된 톤암."""
    label = f" style=\"background-image:url('{escape(art, quote=True)}')\"" if art else ""
    # 판과 같은 좌표(0~100, 중심 50,50)로 그린다. 축은 판 밖 오른쪽 위, 바늘(헤드셸 끝)은 라벨(반지름 18) 밖
    # 홈이 있는 곳(중심에서 약 32)에 닿는다
    arm = ("<svg class='sl-arm' viewBox='0 0 100 100' aria-hidden='true'>"
           "<circle cx='104' cy='6' r='8' fill='#2a2a31' stroke='rgba(255,255,255,.25)' stroke-width='.8'/>"
           "<circle cx='104' cy='6' r='3' fill='#c9c9d1'/>"
           "<rect x='106' y='-6' width='6' height='7' rx='1.5' transform='rotate(20 109 -2.5)' fill='#8d8d96'/>"
           "<path d='M104 6 L98 38 L86 50' fill='none' stroke='#d6d6de' stroke-width='1.8' stroke-linecap='round'"
           " stroke-linejoin='round'/>"
           "<rect x='79.5' y='49' width='9' height='5.5' rx='1.2' transform='rotate(-42 84 51.7)' fill='#d6d6de'/>"
           "<circle cx='81.6' cy='54.2' r='.9' fill='#ffcf7a'/>"
           "</svg>")
    return f"<div class='sl-deck'><div class='sl-vinyl'><div class='label'{label}></div></div>{arm}</div>"


def home_hero(st_, art=None):
    stats ="".join(f"<div class='sl-stat'><b>{v:,}</b><span>{escape(k)}</span></div>" for k, v in (
        ("곡", st_["songs"]), ("아티스트", st_["artists"]), ("샘플링·인터폴레이션 관계", st_["relations"]),
        ("샘플링 원곡", st_["originals"])))
    how = ("<div><b>💬 대화</b><br>곡을 고르고 샘플링 원곡과 제작 과정을 물어보면 근거 문서와 함께 답합니다.</div>"
           "<div><b>🌳 샘플 트리</b><br>원곡과 이 곡을 샘플링한 곡을 한 화면에 펼치고, 번갈아 들어 볼 수 있습니다.</div>"
           "<div><b>🔎 조건으로 찾기</b><br>왼쪽에서 'Daft Punk를 샘플링한 곡'처럼 조건으로 곡을 찾습니다.</div>")
    return (HOME_CSS + "<div class='sl-home'><div class='sl-home-top'><div class='sl-home-text'>"
            "<div class='sl-eyebrow'>Dig the samples</div><div class='sl-title'>Crate Digger</div>"
            "<div class='lead'>좋아하는 곡이 어떤 원곡을 샘플링했는지, 그 원곡은 또 어디에 쓰였는지 따라가 보세요. "
            "Genius·MusicBrainz·위키백과 자료를 근거로 보여 줍니다.</div></div>"
            f"{_turntable(art)}</div>"
            f"<div class='sl-stats'>{stats}</div><div class='sl-how'>{how}</div></div>")


def feat_card(f):
    year = f" · {f['year']}" if f.get("year") else ""
    tags = [f"원곡 {f['up']}", f"샘플링한 곡 {f['down']}"] + ([f"아티스트 설명 {f['notes']}"] if f["notes"] else [])
    return (f"<div class='sl-feat'><img src='{escape(f['art'] or '', quote=True)}' alt=''>"
            f"<b>{escape(f['title'])}</b><small>{escape(f['artist'])}{year}</small>"
            f"<div class='m'>{''.join(f'<span class=sl-tag>{escape(t)}</span>' for t in tags)}</div></div>")


def orig_card(o):
    pic = f"<img src='{escape(o['art'], quote=True)}' alt=''>" if o.get("art") else "<div class='ph'>♪</div>"
    year = f" · {o['year']}" if o.get("year") else ""
    return (f"<div class='sl-orig'>{pic}<div><b>{escape(o['title'])}</b><small>{escape(o['artist'])}{year}</small><br>"
            f"<span class='cnt'>{len(o['by'])}곡이 샘플링</span></div></div><div class='sl-by-h'>샘플링한 곡</div>")


def artist_hero(page, art=None):
    st_ = page["stats"]
    stats = "".join(f"<div class='sl-stat'><b>{escape(str(v))}</b><span>{escape(k)}</span></div>" for k, v in (
        ("곡", st_["songs"]), ("앨범", st_["albums"]), ("샘플링·인터폴레이션 관계", st_["relations"]),
        ("발매 연도", st_["years"])))
    return (HOME_CSS + "<div class='sl-home'><div class='sl-home-top'><div class='sl-home-text'>"
            f"<div class='sl-eyebrow'>Artist</div><div class='sl-title'>{escape(page['name'])}</div>"
            "<div class='lead'>이 아티스트가 직접 발매한 곡을 앨범별로 모았습니다. 이 앱에 수집된 곡 중 "
            "샘플링 관계가 있는 인기 곡 위주라 전체 디스코그래피는 아닙니다.</div></div>"
            f"{_turntable(art)}</div><div class='sl-stats'>{stats}</div></div>")


def producer_hero(page, art=None):
    st_ = page["stats"]
    stats = "".join(f"<div class='sl-stat'><b>{escape(str(v))}</b><span>{escape(k)}</span></div>" for k, v in (
        ("프로듀싱한 곡", st_["songs"]), ("발매 아티스트", st_["artists"]), ("샘플링·인터폴레이션 관계", st_["relations"]),
        ("발매 연도", st_["years"])))
    return (HOME_CSS + "<div class='sl-home'><div class='sl-home-top'><div class='sl-home-text'>"
            f"<div class='sl-eyebrow'>Producer</div><div class='sl-title'>{escape(page['name'])}</div>"
            "<div class='lead'>이 앱에 수집된 곡 가운데 이 프로듀서가 참여한 곡을 발매 아티스트별로 모았습니다. "
            "전체 작업 목록은 아닙니다.</div></div>"
            f"{_turntable(art)}</div><div class='sl-stats'>{stats}</div></div>")


def album_hero(album, artist, art=None):
    songs_ = album["songs"]
    stats = "".join(f"<div class='sl-stat'><b>{escape(str(v))}</b><span>{escape(k)}</span></div>" for k, v in (
        ("수록곡 (수집된 곡)", len(songs_)), ("발매 연도", album.get("year") or "연도 미상"),
        ("샘플링·인터폴레이션 관계", sum(s["up"] for s in songs_))))
    return (HOME_CSS + "<div class='sl-home'><div class='sl-home-top'><div class='sl-home-text'>"
            f"<div class='sl-eyebrow'>Album</div><div class='sl-title'>{escape(album['name'])}</div>"
            f"<div class='lead'>{escape(artist)}의 앨범에서 이 앱에 수집된 곡입니다. "
            "샘플링 관계가 있는 곡 위주라 전체 수록곡은 아닙니다.</div></div>"
            f"{_turntable(art)}</div><div class='sl-stats'>{stats}</div></div>")


def album_head(a, label=True):
    """앨범 카드 머리: 표지·이름·연도·곡 수. label=False면 '수록곡' 소제목은 따로 그린다 (머리만 버튼으로 덮을 때)."""
    pic = f"<img src='{escape(a['art'], quote=True)}' alt=''>" if a.get("art") else "<div class='ph'>♪</div>"
    year = f"{a['year']} · " if a.get("year") else ""
    head = (f"<div class='sl-orig sl-album'>{pic}<div><b>{escape(a['name'])}</b>"
            f"<small>{year}{len(a['songs'])}곡</small></div></div>")
    return head + (BY_LABEL if label else "")


BY_LABEL = "<div class='sl-by-h'>수록곡</div>"


def song_row(s):
    """아티스트 화면의 곡 한 줄: 표지 + 곡명 + 연도·관계 수 + ›."""
    pic = f"<img src='{escape(s['art'], quote=True)}' alt=''>" if s.get("art") else "<div class='ph'>♪</div>"
    meta = " · ".join(x for x in (str(s["year"]) if s.get("year") else "", f"원곡 {s['up']}",
                                  f"샘플링한 곡 {s['down']}" if s["down"] else "") if x)
    return (f"<div class='sl-by'>{pic}<div class='tx'><b>{escape(s['title'])}</b>"
            f"<small>{escape(meta)}</small></div><span class='go'>›</span></div>")


def by_row(s):
    pic = f"<img src='{escape(s['art'], quote=True)}' alt=''>" if s.get("art") else "<div class='ph'>♪</div>"
    year = f" · {s['year']}" if s.get("year") else ""
    return (f"<div class='sl-by'>{pic}<div class='tx'><b>{escape(s['title'])}</b>"
            f"<small>{escape(s['artist'])}{year}</small></div><span class='go'>›</span></div>")


def side_now(rec):
    return (f"<div class='sl-side-now'><img src='{escape(rec.get('art_thumb') or rec.get('art_url') or '', quote=True)}' alt=''>"
            f"<div><b>{escape(rec['title'])}</b><span>{escape(rec['artist'])}</span></div></div>")


def brand():
    # LP판 아이콘: 검은 판 + 홈(groove) + 강조색 라벨 + 가운데 구멍 (움직이지 않는 정적 아이콘)
    lp = ("<svg class='sl-lp' width='38' height='38' viewBox='0 0 32 32' aria-hidden='true'>"
          "<circle cx='16' cy='16' r='15' fill='#0d0d12' stroke='rgba(255,255,255,.28)' stroke-width='1'/>"
          "<circle cx='16' cy='16' r='12.2' fill='none' stroke='rgba(255,255,255,.13)' stroke-width='.8'/>"
          "<circle cx='16' cy='16' r='9.8' fill='none' stroke='rgba(255,255,255,.13)' stroke-width='.8'/>"
          "<path d='M6.5 9.5 A12 12 0 0 1 13 4.6' fill='none' stroke='rgba(255,255,255,.35)' stroke-width='1.2' stroke-linecap='round'/>"
          "<circle cx='16' cy='16' r='5.6' style='fill: var(--accent)'/>"
          "<circle cx='16' cy='16' r='1.4' fill='#0d0d12'/></svg>")
    # 아이콘 위에 투명 '홈' 버튼을 덮는다 (app.py의 brand 컨테이너). 마우스를 올리면 아이콘이 살짝 돈다
    css = ("<style>.st-key-brand { position: relative; gap: 0 !important; }"
           ".st-key-brand [data-testid='stMarkdownContainer'] { margin-bottom: 0 !important; }"
           ".st-key-brand .st-key-brand-home { position: absolute; left: 0; top: 0; width: 40px !important;"
           " height: 40px; margin: 0; z-index: 2; }"
           ".st-key-brand .st-key-brand-home button { width: 40px !important; height: 40px !important;"
           " min-height: 0 !important; padding: 0 !important; opacity: 0; cursor: pointer; }"
           ".sl-lp { transition: transform .5s ease; }"
           ".st-key-brand:has(.st-key-brand-home:hover) .sl-lp { transform: rotate(200deg) scale(1.06); }</style>")
    return f"{css}<div class='sl-brand'>{lp}Crate Digger</div>"


# 섹션 머리 동그라미 안의 그림 아이콘 (글자 아이콘 ↑·↓ 대신 이름으로 고른다)
_ICON_SVG = ("<svg width='20' height='20' viewBox='0 0 24 24' fill='none' stroke='#111' stroke-width='2'"
             " stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>{}</svg>")
SECTION_ICONS = {
    # LP판: 둘러보기 좋은 곡
    "record": _ICON_SVG.format("<circle cx='12' cy='12' r='9'/><circle cx='12' cy='12' r='5.2' stroke-width='1.2'"
                               " opacity='.55'/><circle cx='12' cy='12' r='1.6' fill='#111'/>"),
    # 원곡 하나가 여러 곡으로 갈라짐: 여러 곡이 가져다 쓴 원곡
    "branch": _ICON_SVG.format("<circle cx='5' cy='12' r='2.2' fill='#111'/><path d='M7.2 12H10'/>"
                               "<path d='M10 12c3 0 3-6 6.5-6M10 12h6.5M10 12c3 0 3 6 6.5 6'/>"
                               "<circle cx='18.6' cy='6' r='1.8'/><circle cx='18.6' cy='12' r='1.8'/>"
                               "<circle cx='18.6' cy='18' r='1.8'/>"),
}


def section(title, note="", icon=None, count=None):
    ic = f"<span class='ic'>{SECTION_ICONS.get(icon) or escape(icon)}</span>" if icon else ""
    cnt = f"<span class='cnt'>{count}곡</span>" if count is not None else ""
    n = f"<div class='n'>{escape(note)}</div>" if note else ""
    return f"<div class='sl-section{'' if icon else ' plain'}'>{ic}<span class='t'>{escape(title)}</span>{cnt}{n}</div>"


# 관계 종류 태그에 마우스를 올리면 보이는 설명 (샘플 트리 '원곡' 머리의 설명과 같은 문구)
KIND_HELP = {
    "샘플링": "원곡 녹음을 직접 잘라 쓰는 것",
    "인터폴레이션": "원곡의 멜로디나 구절을 새로 연주하거나 다시 부르는 것",
    "이 곡을 샘플링": "선택한 곡의 녹음을 잘라 쓴 곡",
    "이 곡을 인터폴레이션": "선택한 곡의 멜로디나 구절을 새로 연주하거나 다시 부른 곡",
}


def relation_header(r, reversed_=False):
    year = f" · {r['release_year']}" if r.get("release_year") else ""
    pic = (f"<img src='{escape(r['art_url'], quote=True)}' alt=''>" if r.get("art_url")
           else "<div class='ph'>♪</div>")
    tags = [f"<span class='sl-tag' title='{escape(KIND_HELP.get(k, ''), quote=True)}'>{escape(k)}</span>"
            for k in r.get("kinds") or [r["kind"]]]
    if reversed_:
        tags.append("<span class='sl-tag warn'>⚠ 발매일 역전</span>")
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
