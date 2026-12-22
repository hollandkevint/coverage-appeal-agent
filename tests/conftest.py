from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

from coverage_appeal.notice_parser import TZ


def at(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=TZ)


class FakeClient:
    """Stands in for anthropic.Anthropic. Returns queued texts in order; no network."""

    def __init__(self, texts, stop_reason="end_turn"):
        self.texts = list(texts)
        self.stop_reason = stop_reason
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        text = self.texts.pop(0)
        if isinstance(text, Exception):
            raise text
        return SimpleNamespace(stop_reason=self.stop_reason,
                               content=[SimpleNamespace(type="text", text=text)])


@pytest.fixture
def fake_client():
    return FakeClient
