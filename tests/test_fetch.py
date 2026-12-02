import pytest
import requests

from books_crawler.fetch import FetchError, HttpClient

UA = "books-crawler/1.0 (learning project for superpowers workflow)"


class FakeResponse:
    def __init__(self, body: bytes = b"", status_code: int = 200):
        self.content = body
        self.status_code = status_code


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "timeout": timeout})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClock:
    def __init__(self, value: float = 0.0):
        self.value = value

    def __call__(self) -> float:
        return self.value


def test_fetch_error_carries_url():
    exc = FetchError("boom", url="https://x.test/p")
    assert exc.url == "https://x.test/p"
    assert str(exc) == "boom"
    assert FetchError("boom").url is None


def test_get_decodes_utf8():
    session = FakeSession(FakeResponse("£51.77 O’Brien".encode("utf-8")))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    assert client.get("https://example.test/") == "£51.77 O’Brien"


def test_sends_user_agent_and_timeout():
    session = FakeSession(FakeResponse(b"ok"))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    client.get("https://example.test/")
    assert session.calls[0]["headers"]["User-Agent"] == UA
    assert session.calls[0]["timeout"] == 15.0


def test_waits_between_requests():
    slept = []
    clock = FakeClock(0.0)
    session = FakeSession(FakeResponse(b"a"), FakeResponse(b"b"))
    client = HttpClient(UA, delay=1.0, session=session, sleep=slept.append, clock=clock)
    client.get("https://example.test/1")
    assert slept == []
    clock.value = 0.3
    client.get("https://example.test/2")
    assert slept == [pytest.approx(0.7)]


def test_no_wait_when_enough_time_passed():
    slept = []
    clock = FakeClock(0.0)
    session = FakeSession(FakeResponse(b"a"), FakeResponse(b"b"))
    client = HttpClient(UA, delay=1.0, session=session, sleep=slept.append, clock=clock)
    client.get("https://example.test/1")
    clock.value = 2.0
    client.get("https://example.test/2")
    assert slept == []


def test_retries_three_attempts_with_backoff():
    slept = []
    session = FakeSession(
        requests.ConnectionError("boom"), requests.Timeout("slow"), FakeResponse(b"ok")
    )
    client = HttpClient(
        UA, session=session, sleep=slept.append, clock=FakeClock()
    )
    assert client.get("https://example.test/") == "ok"
    assert len(session.calls) == 3
    assert slept == [1, 2]


def test_gives_up_after_three_attempts():
    session = FakeSession(*[requests.Timeout("slow")] * 3)
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    with pytest.raises(FetchError):
        client.get("https://example.test/")
    assert len(session.calls) == 3


def test_404_is_not_retried():
    session = FakeSession(FakeResponse(b"nope", status_code=404))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    with pytest.raises(FetchError) as excinfo:
        client.get("https://example.test/missing")
    assert len(session.calls) == 1
    assert "404" in str(excinfo.value)
    assert "https://example.test/missing" in str(excinfo.value)


def test_500_is_retried():
    session = FakeSession(FakeResponse(b"", status_code=500), FakeResponse(b"ok"))
    client = HttpClient(UA, session=session, sleep=lambda s: None, clock=FakeClock())
    assert client.get("https://example.test/") == "ok"
    assert len(session.calls) == 2
