"""Credential presence checks. Reads names only, never prints a value."""
from __future__ import annotations

import os
from pathlib import Path


def anthropic_credential() -> str | None:
    """Where an Anthropic credential would come from, or None. Mirrors the SDK's lookup order."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "ANTHROPIC_API_KEY"
    if os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "ANTHROPIC_AUTH_TOKEN"
    if os.environ.get("ANTHROPIC_PROFILE") or (Path.home() / ".config" / "anthropic").exists():
        return "ant auth profile"
    return None
