"""화면에서 곡 문서를 (다시) 수집·색인하거나, 수집 목록 밖의 곡(예: 샘플 트리의 원곡)을 즉석으로 추가한다."""
import json

from src.collect.docs import collect_song_docs
from src.collect.genius_client import GeniusClient
from src.collect.songs import build_record, meta_metadata, meta_text
from src.collect.wikipedia import WikiClient
from src.rag.llm import get_chat
from src.store.catalog import ROOT, save_added
from src.store.chroma_store import upsert_documents
from src.store.song_docs import index_bundle, make_splitter

DOCS_DIR = ROOT / "data" / "docs"


def collect_and_index(rag, rec, progress=None):
    """곡 1건의 외부 문서를 수집(캐시 활용)하고 song_docs에 색인한다. 반환: 수집 결과 묶음."""
    cfg = rag.cfg
    say = progress or (lambda msg: None)
    genius = GeniusClient(min_interval=cfg["collect"]["genius_min_interval"])
    wiki = WikiClient(min_interval=cfg["docs"]["wiki_min_interval"])
    bundle = collect_song_docs(rec, get_chat(cfg), genius, wiki, cfg["docs"], progress=say)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / f"{rec['id']}.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=1), encoding="utf-8")
    say(f"문서 {len(bundle['docs'])}건 청킹·색인 중")
    index_bundle(rag.docs_store, bundle, make_splitter(cfg), cfg["store"]["embed_batch_size"])
    return bundle


def add_song(rag, song_id, progress=None):
    """Genius 곡 id로 곡 레코드를 만들고 song_meta·song_docs에 색인한 뒤 곡 목록에 추가한다."""
    cfg = rag.cfg
    say = progress or (lambda msg: None)
    say("Genius에서 곡 정보 가져오는 중")
    genius = GeniusClient(min_interval=cfg["collect"]["genius_min_interval"])
    song = genius.song(song_id)
    seed = {"name": song["primary_artist"]["name"], "genre": "미지정"}
    rec = build_record(song, seed, cfg["collect"], require_samples=False)
    rec["source"] = "genius (화면에서 추가)"
    say("곡 메타데이터 색인 중")
    upsert_documents(rag.meta_store, [str(rec["id"])], [meta_text(rec, cfg["meta"]["description_chars"])],
                     [meta_metadata(rec)], cfg["store"]["embed_batch_size"])
    bundle = collect_and_index(rag, rec, progress=say)
    save_added(rec)
    return rec, bundle
