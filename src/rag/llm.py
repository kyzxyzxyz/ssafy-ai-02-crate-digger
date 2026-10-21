"""SSAFY GMS(OpenAI 호환) 채팅 모델 호출. JSON 출력 프롬프트는 결과를 캐시한다 (NF2002)."""
import hashlib
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "cache" / "llm"


class LLMError(RuntimeError):
    pass


def get_chat(cfg, temperature=0, model_key="chat_model"):
    """model_key: config.yaml llm 아래 모델 이름 키 (chat_model: 프롬프트 1·2, answer_model: 프롬프트 3)."""
    load_dotenv(ROOT / ".env")
    key = os.getenv("GMS_API_KEY")
    if not key:
        raise LLMError("GMS_API_KEY가 .env에 없습니다.")
    return ChatOpenAI(model=cfg["llm"][model_key], base_url=cfg["llm"]["base_url"], api_key=key,
                      temperature=temperature, max_retries=3, timeout=60)


def parse_json(text):
    """```json 펜스나 앞뒤 설명이 섞여도 첫 JSON 배열/객체를 꺼낸다."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"(\[.*\]|\{.*\})", text, re.DOTALL)
        if not m:
            raise LLMError("LLM 응답에서 JSON을 찾지 못했습니다.")
        return json.loads(m.group(1))


def call_json(chat, system, user, namespace):
    """같은 프롬프트·입력이면 캐시된 결과를 쓴다."""
    key = hashlib.sha1(json.dumps([chat.model_name, system, user], ensure_ascii=False).encode("utf-8")).hexdigest()
    cache_file = CACHE_DIR / namespace / f"{key[:20]}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    resp = chat.invoke([SystemMessage(content=system), HumanMessage(content=user)])
    data = parse_json(resp.content)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data
