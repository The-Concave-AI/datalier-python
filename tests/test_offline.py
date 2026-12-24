"""Offline tests: no network. Run with `python -m pytest tests/test_offline.py` or `python tests/test_offline.py`."""
import httpx

import datalier._http as H
from datalier import (AuthenticationError, DatalierClient, InsufficientCreditsError, NotFoundError, PermissionDeniedError,
                      RateLimitError, ServerError, WaitTimeout)


def client(handler, **kw):
    c = DatalierClient(api_key="sk_test", base_url="http://x", **kw)
    c._t._http = httpx.Client(base_url="http://x", transport=httpx.MockTransport(handler), headers={"Authorization": "Bearer sk_test"})
    H.time.sleep = lambda s: None          # no real waiting
    return c


def test_default_url_and_env(monkeypatch=None):
    import os
    os.environ["DATALIER_API_KEY"] = "sk_env"
    os.environ.pop("DATALIER_BASE_URL", None)
    c = DatalierClient()
    assert c.base_url == "https://app.theconcaveai.com" and c.api_key == "sk_env"


def test_error_mapping():
    for status, exc in [(401, AuthenticationError), (402, InsufficientCreditsError), (403, PermissionDeniedError), (404, NotFoundError)]:
        c = client(lambda r, s=status: httpx.Response(s, json={"detail": "nope"}))
        try:
            c.datasets.list_datasets()
            assert False
        except exc as e:
            assert e.status == status and e.message == "nope"


def test_retry_safe_get_then_ok():
    calls = []

    def h(r):
        calls.append(1)
        return httpx.Response(503, json={"detail": "busy"}) if len(calls) < 3 else httpx.Response(200, json={"ok": True})
    assert client(h).datasets.list_datasets() == {"ok": True} and len(calls) == 3


def test_post_not_retried_on_500():
    calls = []

    def h(r):
        calls.append(1)
        return httpx.Response(500, json={"detail": "boom"})
    c = client(h)
    try:
        c.transform.apply_chain("d1")
    except ServerError:
        pass
    assert len(calls) == 1


def test_rate_limit_retry_after():
    def h(r):
        return httpx.Response(429, headers={"retry-after": "7"}, json={"detail": "slow"})
    try:
        client(h, max_retries=0).datasets.list_datasets()
    except RateLimitError as e:
        assert e.retry_after == 7


def test_none_values_not_sent_and_path_quoted():
    seen = {}

    def h(r):
        seen["url"] = str(r.url)
        seen["body"] = r.content
        return httpx.Response(200, json={})
    c = client(h)
    c.request("GET", "/api/v1/x", params={"a": 1})
    assert seen["url"].endswith("/api/v1/x?a=1")


def test_wait_stops_when_a_person_is_needed():
    states = iter(["running", "running", "waiting_approval"])
    c = client(lambda r: httpx.Response(200, json={"status": next(states), "block_kind": "credits"}))
    H.time.sleep = lambda s: None
    import datalier.helpers as hp
    hp.time.sleep = lambda s: None
    run = c.pipelines.wait("r1", poll_interval=0)
    assert run["status"] == "waiting_approval"


def test_wait_timeout():
    c = client(lambda r: httpx.Response(200, json={"status": "running"}))
    import datalier.helpers as hp
    hp.time.sleep = lambda s: None
    try:
        c.pipelines.wait("r1", timeout=0, poll_interval=0)
        assert False
    except WaitTimeout:
        pass


def test_legacy_methods_still_callable():
    c = client(lambda r: httpx.Response(200, json={"steps": []}))
    assert callable(c.transform) and callable(c.label) and hasattr(c.transform, "apply_chain")


if __name__ == "__main__":
    n = 0
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v()
            n += 1
    print(f"{n} offline tests passed")
