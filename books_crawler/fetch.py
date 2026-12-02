"""Minimal HTTP client for books.toscrape.com.

The client owns everything about *how* a page is requested: the user agent it
identifies itself with, the request timeout, the UTF-8 decoding of the body, the
politeness delay between two consecutive requests, and how transient failures
are retried.
"""

import time

import requests

#: How many times one URL is attempted before giving up.
MAX_ATTEMPTS = 3

#: Wait before the second and third attempt. Backoff replaces the politeness
#: delay for that attempt, it is never added on top of it.
RETRY_BACKOFF = (1.0, 2.0)


class FetchError(Exception):
    """Raised when a page cannot be fetched.

    ``url`` is the URL that failed, kept as an attribute so callers can report
    it without parsing the message.
    """

    def __init__(self, message: str, url: str | None = None) -> None:
        super().__init__(message)
        self.url = url


class HttpClient:
    """Fetches pages politely: one request at a time, spaced by ``delay`` seconds.

    ``session``, ``sleep`` and ``clock`` are injectable so tests can run without
    touching the network or the real passage of time.
    """

    def __init__(
        self,
        user_agent: str,
        delay: float = 1.0,
        timeout: float = 15.0,
        session=None,
        sleep=time.sleep,
        clock=time.monotonic,
    ) -> None:
        self.user_agent = user_agent
        self.delay = delay
        self.timeout = timeout
        self.session = requests.Session() if session is None else session
        self.sleep = sleep
        self.clock = clock
        self._last_end = None

    def get(self, url: str) -> str:
        """Fetch ``url`` and return its body decoded as UTF-8.

        The first request is sent immediately; later requests wait until at
        least ``delay`` seconds have passed since the previous response was
        received, so the delay is never applied twice in a row nor added on top
        of a wait that already covered it.

        Timeouts, network errors and 5xx responses are transient: they are
        retried up to ``MAX_ATTEMPTS`` times, with ``RETRY_BACKOFF`` replacing
        the politeness delay for the retried attempts. 4xx responses are not
        retried. When every attempt fails a :class:`FetchError` reports the URL
        and the last status/message.
        """
        if self._last_end is not None:
            wait = self.delay - (self.clock() - self._last_end)
            if wait > 0:
                self.sleep(wait)

        last_failure = ""
        for attempt in range(MAX_ATTEMPTS):
            if attempt:
                self.sleep(RETRY_BACKOFF[attempt - 1])

            try:
                response = self.session.get(
                    url,
                    headers={"User-Agent": self.user_agent},
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                last_failure = f"{type(exc).__name__}: {exc}"
                continue
            finally:
                # Politeness for the *next* call is measured from the end of the
                # last attempt, whether that attempt succeeded or failed.
                self._last_end = self.clock()

            status = response.status_code
            if status >= 500:
                last_failure = f"status {status}"
                continue
            if status >= 400:
                raise FetchError(f"GET {url} failed with status {status}", url=url)

            return response.content.decode("utf-8")

        raise FetchError(
            f"GET {url} failed after {MAX_ATTEMPTS} attempts: {last_failure}",
            url=url,
        )

