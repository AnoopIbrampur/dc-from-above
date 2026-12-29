from dcfa import http


def test_cache_key_is_order_independent():
    a = http.cache_key("GET", "https://x/y", {"a": 1, "b": 2})
    b = http.cache_key("get", "https://x/y", {"b": 2, "a": 1})
    assert a == b


def test_cache_key_differs_by_body():
    a = http.cache_key("POST", "https://x/y", None, {"q": 1})
    b = http.cache_key("POST", "https://x/y", None, {"q": 2})
    assert a != b


def test_cached_response_skips_network(tmp_path, monkeypatch):
    calls = []

    class Resp:
        content = b"hello"
        status_code = 200

        def raise_for_status(self):
            pass

    def fake_request(*a, **k):
        calls.append(1)
        return Resp()

    monkeypatch.setattr(http._session, "request", fake_request)
    assert http.fetch("https://example.test/a", cache_dir=tmp_path, interval=0) == b"hello"
    assert http.fetch("https://example.test/a", cache_dir=tmp_path, interval=0) == b"hello"
    assert len(calls) == 1


def test_user_agent_is_generic():
    assert "@" not in http.USER_AGENT  # no personal email in requests


def test_a_busy_host_is_given_the_time_it_asks_for(tmp_path, monkeypatch):
    waits, codes = [], [429, 503, 200]

    class Resp:
        content = b"ok"
        headers = {"Retry-After": "30"}  # noqa: RUF012

        def __init__(self, code):
            self.status_code = code

        def raise_for_status(self):
            assert self.status_code == 200

    monkeypatch.setattr(http._session, "request", lambda *a, **k: Resp(codes.pop(0)))
    monkeypatch.setattr(http.time, "sleep", waits.append)
    assert http.fetch("https://example.test/b", cache_dir=tmp_path, interval=0) == b"ok"
    assert waits == [30, 30]
    assert [http._busy_wait(None, k) for k in range(6)] == [5, 10, 20, 40, 80, 120]


def test_a_block_is_not_retried(tmp_path, monkeypatch):
    calls = []

    class Resp:
        content = b""
        status_code = 403

        def raise_for_status(self):
            raise RuntimeError("blocked")

    monkeypatch.setattr(http._session, "request", lambda *a, **k: calls.append(1) or Resp())
    try:
        http.fetch("https://example.test/c", cache_dir=tmp_path, interval=0)
    except RuntimeError:
        pass
    assert calls == [1]
