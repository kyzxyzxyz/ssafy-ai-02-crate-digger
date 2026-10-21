"""외부 API 공통 클라이언트 (NF2002 캐시, NF2006 재시도·호출 간격·User-Agent)."""
import hashlib
import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


class ApiError(RuntimeError):
    pass


def user_agent():
    """위키미디어·MusicBrainz는 연락처가 있는 User-Agent를 요구한다 (NF2006)."""
    load_dotenv(ROOT / ".env")
    contact = os.getenv("CONTACT_EMAIL")
    if not contact:
        raise ApiError("CONTACT_EMAIL이 .env에 없습니다. 외부 API User-Agent에 연락처가 필요합니다.")
    return f"CrateDigger/0.1 (SSAFY education project; {contact})"


class CachedApiClient:
    """GET 응답을 JSON 파일로 캐시하고, 호출 간격과 재시도를 지킨다."""

    def __init__(self, base_url, cache_dir, headers=None, min_interval=0.5, max_retries=3, timeout=15):
        self.base_url = base_url
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent(), **(headers or {})})
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.timeout = timeout
        self._last_call = 0.0

    def _cache_path(self, path, params):
        key = json.dumps([path, sorted(params.items())], ensure_ascii=False)
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
        name = path.strip("/").replace("/", "_").replace(".", "_") or "root"
        return self.cache_dir / f"{name}_{digest}.json"

    def postprocess(self, data):
        """캐시에 쓰기 전에 응답을 다듬는다 (하위 클래스에서 재정의)."""
        return data

    def get(self, path, use_cache=True, **params):
        cache_file = self._cache_path(path, params)
        if use_cache and cache_file.exists():
            return json.loads(cache_file.read_text(encoding="utf-8"))

        last_err = None
        for attempt in range(1, self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()
            try:
                resp = self.session.get(self.base_url + path, params=params, timeout=self.timeout)
            except requests.RequestException as e:
                last_err = e
            else:
                if resp.status_code == 200:
                    data = self.postprocess(resp.json())
                    cache_file.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
                    return data
                if resp.status_code in (401, 403, 404):
                    raise ApiError(f"{path} -> HTTP {resp.status_code}")
                last_err = ApiError(f"{path} -> HTTP {resp.status_code}")
                retry_after = resp.headers.get("Retry-After", "")
                if resp.status_code == 429 and retry_after.isdigit():
                    time.sleep(int(retry_after) + 1)  # 서버가 정한 대기 시간을 지킨다
                    continue
            time.sleep(2 ** attempt)
        raise ApiError(f"{path} 호출 실패: {last_err}")
