from __future__ import annotations

from typing import Any, Dict, List, TypedDict

from models import MealPlan, MealRequest, RetrievalHit


class NutriGraphState(TypedDict, total=False):
    user_query: str
    user_profile: Dict[str, Any]
    request: MealRequest
    candidates: List[RetrievalHit]
    plan: MealPlan
    retrieval_backend: str
    cache_key: str
    cache_hit: bool
    recovery_count: int
    needs_recovery: bool
    trace: List[str]
    final_response: str
