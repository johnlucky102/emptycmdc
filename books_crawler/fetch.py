"""Minimal HTTP client for books.toscrape.com.

The client owns everything about *how* a page is requested: the user agent it
identifies itself with, the request timeout, the UTF-8 decoding of the body, and
the politeness delay between two consecutive requests.
"""

import time

import requests


class FetchError(Exception):
    """Raised when a page cannot be fetched."""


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
        """
        if self._last_end is not None:
            wait = self.delay - (self.clock() - self._last_end)
            if wait > 0:
                self.sleep(wait)

        response = self.session.get(
            url,
            headers={"User-Agent": self.user_agent},
            timeout=self.timeout,
        )
        self._last_end = self.clock()

        return response.content.decode("utf-8")
