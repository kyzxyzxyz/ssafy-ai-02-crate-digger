"""작업 순서 4-1: 곡마다 외부 문서를 수집해 data/docs/{song_id}.json에 저장한다.

사용법: python scripts/collect_docs.py [--limit N] [--song SONG_ID ...] [--force]
이미 수집한 곡은 건너뛴다(--force면 다시). 검색·API·LLM 응답은 data/cache/에 캐시되어
같은 검색어를 다시 호출하지 않는다 (NF2002). 수집한 검색어 목록은 data/collected_queries.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.collect.docs import collect_song_docs  # noqa: E402
from src.collect.genius_client import GeniusClient  # noqa: E402
from src.collect.http_cache import ApiError  # noqa: E402
from src.collect.wikipedia import WikiClient  # noqa: E402
from src.rag.llm import LLMError, get_chat  # noqa: E402
from src.store.chroma_store import load_config  # noqa: E402

SONGS = ROOT / "data" / "songs.json"
DOCS_DIR = ROOT / "data" / "docs"
QUERY_LOG = ROOT / "data" / "collected_queries.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--song", type=int, nargs="*")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    records = json.loads(SONGS.read_text(encoding="utf-8"))
    if args.song:
        records = [r for r in records if r["id"] in args.song]
    if args.limit:
        records = records[: args.limit]

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    query_log = json.loads(QUERY_LOG.read_text(encoding="utf-8")) if QUERY_LOG.exists() else {}
    chat = get_chat(cfg)
    genius = GeniusClient(min_interval=cfg["collect"]["genius_min_interval"])
    wiki = WikiClient(min_interval=cfg["docs"]["wiki_min_interval"])

    done = failed = skipped = 0
    started = time.monotonic()
    for n, rec in enumerate(records, 1):
        out = DOCS_DIR / f"{rec['id']}.json"
        if out.exists() and not args.force:
            skipped += 1
            continue
        try:
            bundle = collect_song_docs(rec, chat, genius, wiki, cfg["docs"])
        except (ApiError, LLMError) as e:
            failed += 1
            print(f"[{n}/{len(records)}] 실패 {rec['full_title']}: {e}")
            continue
        out.write_text(json.dumps(bundle, ensure_ascii=False, indent=1), encoding="utf-8")
        for q in bundle["queries"]:
            query_log.setdefault(q, [])
            if rec["id"] not in query_log[q]:
                query_log[q].append(rec["id"])
        QUERY_LOG.write_text(json.dumps(query_log, ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
        kinds = {}
        for d in bundle["docs"]:
            kinds[d["source_type"]] = kinds.get(d["source_type"], 0) + 1
        sel = sum(c["selected"] for c in bundle["candidates"])
        print(f"[{n}/{len(records)}] {rec['full_title']}: 검색어 {len(bundle['queries'])}, "
              f"위키 후보 {len(bundle['candidates'])}→{sel}, 문서 {kinds}  ({time.monotonic() - started:.0f}s)",
              flush=True)

    print(f"\n수집 {done}곡, 건너뜀 {skipped}곡, 실패 {failed}곡. 검색어 누적 {len(query_log)}개")


if __name__ == "__main__":
    main()
