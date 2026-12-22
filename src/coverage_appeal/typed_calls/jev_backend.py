"""Slot for Jev (TypeSafe's decision model). Not wired yet.

Kevin's call on 2026-12-16: plain LLM classifier first, Jev later. When this is built it
must return the same TypedResult shape: Noul -> p_yes, Choice -> distribution and
confidence. Until then every call returns an error, and the policy applies the safe-side
failure rule, so selecting this backend by mistake can never skip the nurse-first stop.
"""
from __future__ import annotations

from .contract import TypedCall, TypedResult


class JevBackend:
    name = "jev"
    model_id = "jev-unpinned"

    def classify(self, call: TypedCall) -> TypedResult:
        return TypedResult(name=call.name, backend="jev", model_id=self.model_id,
                           error="jev backend not configured")
