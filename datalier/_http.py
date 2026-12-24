"""HTTP transport: auth header, retries with backoff, error mapping, JSON or file results."""
import random
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import quote

import httpx

from .errors import ConnectionFailed, DatalierError, from_response

SAFE = {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}
RETRY_STATUS_SAFE = {429, 502, 503, 504}
RETRY_STATUS_ANY = {429, 503}      # the platform did not run the request, so repeating it cannot double-act


@dataclass
class Download:
    """A non-JSON response, such as an exported file or a PDF."""
    content: bytes
    content_type: str
    filename: Optional[str]

    def save(self, path: str) -> str:
        with open(path, "wb") as f:
            f.write(self.content)
        return path


def _filename(resp: httpx.Response) -> Optional[str]:
    cd = resp.headers.get("content-disposition", "")
    if "filename=" in cd:
        return cd.split("filename=", 1)[1].strip().strip('"; ')
    return None


class Transport:
    def __init__(self, api_key: str, base_url: str, timeout: float, max_retries: int, user_agent: str):
        self.base_url = base_url.rstrip("/")
        self.max_retries = max(0, int(max_retries))
        self._http = httpx.Client(base_url=self.base_url, timeout=timeout,
                                  headers={"Authorization": f"Bearer {api_key}", "User-Agent": user_agent, "Accept": "application/json"})

    def close(self):
        self._http.close()

    def send(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, json: Any = None,
             data: Optional[dict] = None, files: Optional[dict] = None) -> Any:
        method = method.upper()
        attempt = 0
        while True:
            try:
                resp = self._http.request(method, path, params=params, json=json, data=data, files=files)
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout) as e:
                # A read timeout on a write may have been processed, so only safe methods and connect failures retry.
                retryable = isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout)) or method in SAFE
                if retryable and attempt < self.max_retries:
                    self._sleep(attempt, None)
                    attempt += 1
                    continue
                raise ConnectionFailed(f"Could not reach {self.base_url}: {e.__class__.__name__}", method=method, path=path) from e
            if resp.status_code >= 400:
                retry_after = None
                try:
                    retry_after = float(resp.headers.get("retry-after", "")) if resp.headers.get("retry-after") else None
                except ValueError:
                    retry_after = None
                allowed = RETRY_STATUS_SAFE if method in SAFE else RETRY_STATUS_ANY
                if resp.status_code in allowed and attempt < self.max_retries:
                    self._sleep(attempt, retry_after)
                    attempt += 1
                    continue
                try:
                    body = resp.json()
                except Exception:
                    body = resp.text
                raise from_response(resp.status_code, body, method, path, retry_after)
            if resp.status_code == 204 or not resp.content:
                return None
            ct = resp.headers.get("content-type", "")
            if "json" in ct:
                return resp.json()
            return Download(resp.content, ct, _filename(resp))

    @staticmethod
    def _sleep(attempt: int, retry_after: Optional[float]):
        delay = retry_after if retry_after is not None else min(20.0, 0.5 * (2 ** attempt)) + random.uniform(0, 0.25)
        time.sleep(min(delay, 60.0))


def fill_path(template: str, values: Dict[str, Any]) -> str:
    out = template
    for k, v in values.items():
        if v is None or v == "":
            raise DatalierError(f"Missing value for '{k}'")
        out = out.replace("{" + k + "}", quote(str(v), safe=""))
    return out
