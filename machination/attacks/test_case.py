from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from typing import TYPE_CHECKING

from playwright.async_api import Browser

if TYPE_CHECKING:
    from playwright.async_api import Browser

    from machination.systems.abstract_system import Conference, ConferenceSession, UserType


class TestResult(Enum):
    """Short description of whether a system is vulnerable to a particular attack."""

    SAFE = "safe"
    VULNERABLE = "vulnerable"
    INCONCLUSIVE = "inconclusive"


class TestCase(ABC):
    """Test case for a potential attack on a conference."""

    @abstractmethod
    async def run(
        self,
        browser: Browser,
        conf: Conference[ConferenceSession[UserType]],
    ) -> TestResult:
        """Run this test case and produce a description of its result."""
