"""작업 순서 5 확인용 CLI: 곡을 골라 질문하고 답변과 인용 근거를 본다.

사용법:
  python scripts/ask.py --song 525 "이 곡이 샘플링한 원곡은 뭐야?"
  python scripts/ask.py --song 525 --top-k 3 "..."      # Top-k 바꿔 근거 목록 비교
  python scripts/ask.py --song 525 --mmr "..."          # MMR 검색
  python scripts/ask.py --graph                         # 그래프 구조(mermaid) 출력
  python scripts/ask.py --find stronger                 # 제목으로 곡 id 찾기
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.rag.graph import SongRag  # noqa: E402
from src.rag.llm import LLMError  # noqa: E402
from src.store.chroma_store import StoreError  # noqa: E402


def print_result(res, show_all):
    print("\n[답변]\n" + res["answer"])
    print(f"\n[인용된 근거] {len(res['cited'])}개 / 검색된 근거 {len(res['evidences'])}개")
    if not res["cited"]:
        print("  답변에 인용된 근거가 없습니다.")
    for e in res["cited"]:
        print(f"  [근거 {e['n']}] {e['kind']} · {e['source']} — {e['title']}\n           {e['url']}")
    if show_all:
        print("\n[검색된 전체 근거]")
        for e in res["evidences"]:
            score = "" if e["score"] is None else f" (거리 {e['score']})"
            print(f"  {e['n']:>2}. {e['kind']} · {e['source']} — {e['title']}{score}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="?")
    ap.add_argument("--song", type=int)
    ap.add_argument("--top-k", type=int)
    ap.add_argument("--mmr", action="store_true")
    ap.add_argument("--all", action="store_true", help="검색된 전체 근거도 출력")
    ap.add_argument("--graph", action="store_true")
    ap.add_argument("--find")
    args = ap.parse_args()

    if args.find:
        songs = json.loads((ROOT / "data" / "songs.json").read_text(encoding="utf-8"))
        for s in songs:
            if args.find.lower() in s["full_title"].lower():
                print(s["id"], s["full_title"])
        return

    rag = SongRag()
    if args.graph:
        print(rag.graph.get_graph().draw_mermaid())
        return
    if not (args.song and args.question):
        ap.error("--song과 질문이 필요합니다.")
    rag.check_index()
    overrides = {}
    if args.top_k:
        overrides["top_k"] = args.top_k
    if args.mmr:
        overrides["use_mmr"] = True
    print_result(rag.ask(args.song, args.question, **overrides), args.all)


if __name__ == "__main__":
    try:
        main()
    except (StoreError, LLMError) as e:
        print(f"오류: {e}")
        sys.exit(1)
