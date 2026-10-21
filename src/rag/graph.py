"""LangGraph RAG: retrieve → generate 2노드 (F2006~F2008).

retrieve: 선택 곡의 song_meta 청크는 검색 없이 항상 포함 + song_docs에서 song_id로 좁혀 유사도(또는 MMR) Top-k
          → 병합·중복 제거
generate: 프롬프트 3으로 근거만 사용해 답변 → 본문의 [근거 N]을 찾아 실제 인용된 근거만 남김
"""
from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from src.rag.evidence import cited_evidence, format_for_prompt, make_evidence, merge_evidence
from src.rag.llm import get_chat
from src.rag.prompts import ANSWER_SYSTEM, ANSWER_USER
from src.rag.safety import redact_lyrics, titles_from_evidence
from src.store.catalog import load_songs, related_titles
from src.store.chroma_store import StoreError, get_collection, load_config

NOT_FOUND = "문서에서 확인되지 않습니다."


class RagState(TypedDict, total=False):
    song_id: int
    question: str
    history: list          # [(질문, 답변), ...] 같은 곡의 이전 대화
    top_k: int             # 지정하면 config 값 대신 사용 (Top-k 비교용)
    use_mmr: bool          # 지정하면 config 값 대신 사용 (MMR 비교용)
    evidences: list        # 병합된 전체 근거
    answer: str
    cited: list            # 답변에 실제 인용된 근거


class SongRag:
    def __init__(self, cfg=None):
        self.cfg = cfg or load_config()
        self.meta_store = get_collection(self.cfg["store"]["song_meta_collection"], self.cfg)
        self.docs_store = get_collection(self.cfg["store"]["song_docs_collection"], self.cfg)
        self.chat = get_chat(self.cfg, model_key="answer_model")
        self.graph = self._build()

    def check_index(self):
        """색인이 비어 있으면 안내용 예외 (F2012)."""
        if self.meta_store._collection.count() == 0 or self.docs_store._collection.count() == 0:
            raise StoreError("색인이 없습니다. scripts/index_song_meta.py와 scripts/index_song_docs.py를 먼저 실행하세요.")

    # ---------- 노드 ----------
    def retrieve(self, state: RagState):
        song_id = state["song_id"]
        rcfg = self.cfg["retrieve"]
        got = self.meta_store.get(ids=[str(song_id)], include=["documents", "metadatas"])
        meta_items = [make_evidence(i, d, m) for i, d, m in zip(got["ids"], got["documents"], got["metadatas"])]

        use_mmr = state.get("use_mmr", rcfg["mmr"]["enabled"])
        flt = {"song_id": song_id}
        if use_mmr:
            m = rcfg["mmr"]
            docs = self.docs_store.max_marginal_relevance_search(
                state["question"], k=state.get("top_k", m["k"]), fetch_k=m["fetch_k"],
                lambda_mult=m["lambda_mult"], filter=flt)
            scored = [(d, None) for d in docs]
        else:
            scored = self.docs_store.similarity_search_with_score(
                state["question"], k=state.get("top_k", rcfg["top_k"]), filter=flt)
        doc_items = [make_evidence(d.id, d.page_content, d.metadata,
                                   None if s is None else round(float(s), 4)) for d, s in scored]
        return {"evidences": merge_evidence(meta_items, doc_items)}

    def generate(self, state: RagState):
        evidences = state["evidences"]
        if not evidences:
            return {"answer": NOT_FOUND, "cited": []}
        history = ""
        for q, a in (state.get("history") or [])[-3:]:
            history += f"이전 질문: {q}\n이전 답변: {a}\n\n"
        user = ANSWER_USER.format(song_title=evidences[0]["title"].replace(" — 곡 메타데이터", ""),
                                  evidence=format_for_prompt(evidences), history=history,
                                  question=state["question"])
        resp = self.chat.invoke([SystemMessage(content=ANSWER_SYSTEM), HumanMessage(content=user)])
        rec = load_songs().get(state["song_id"])
        titles = (related_titles(rec) if rec else []) + titles_from_evidence(evidences)
        answer = redact_lyrics(resp.content.strip(), titles)
        return {"answer": answer, "cited": cited_evidence(answer, evidences)}

    def _build(self):
        g = StateGraph(RagState)
        g.add_node("retrieve", self.retrieve)
        g.add_node("generate", self.generate)
        g.add_edge(START, "retrieve")
        g.add_edge("retrieve", "generate")
        g.add_edge("generate", END)
        return g.compile()

    # ---------- 진입점 ----------
    def ask(self, song_id, question, history=None, **overrides):
        state = {"song_id": int(song_id), "question": question, "history": history or [], **overrides}
        return self.graph.invoke(state)

    def stream(self, song_id, question, history=None, **overrides):
        """노드 단위 진행 상태를 받을 때 (UI 진행 표시, F2012). (노드 이름, 갱신된 상태)를 순서대로 낸다."""
        state = {"song_id": int(song_id), "question": question, "history": history or [], **overrides}
        for update in self.graph.stream(state, stream_mode="updates"):
            yield from update.items()
