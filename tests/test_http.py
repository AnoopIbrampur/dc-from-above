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
