from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Browser


class Conference(ABC):
    """Conference on a conferencing server."""

    @abstractmethod
    async def new_session(self, browser: Browser, user_name: str) -> ConferenceSession:
        """Start a new session in the given browser."""
        raise NotImplementedError


class ConferenceSession:
    """Session within a conference.

    There may be multiple conferencing sessions within a conference."""

    def __init__(self, user_name: str) -> None:
        self.user_name = user_name
