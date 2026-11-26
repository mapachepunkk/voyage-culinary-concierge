"""Session state helpers and SessionService / MemoryService factories."""

from __future__ import annotations

from typing import Any, MutableMapping

from google.adk.memory import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from .config import CONFIG, ConciergeConfig
from .observability import LOGGER

USER_DIETARY_KEY = "user:dietary_restrictions"
USER_PROTEIN_GOAL_KEY = "user:daily_protein_goal_g"
USER_PACE_KEY = "user:preferred_pace"
USER_HOME_AIRPORT_KEY = "user:home_airport"
USER_MAX_BUDGET_KEY = "user:max_trip_budget_usd"
APP_CATALOG_VERSION_KEY = "app:synthetic_catalog_version"

DEFAULT_STATE_TEMPLATE_VALUES: dict[str, Any] = {
    USER_DIETARY_KEY: ["vegetarian", "high-protein"],
    USER_PROTEIN_GOAL_KEY: 100,
    USER_PACE_KEY: "balanced",
    USER_HOME_AIRPORT_KEY: "SFO",
    USER_MAX_BUDGET_KEY: 2000.0,
    APP_CATALOG_VERSION_KEY: "2026.11-synthetic",
    "selected_city": "unspecified",
    "travel_options": "Pending travel logistics lookup.",
    "culinary_plan": "Pending vegetarian and protein meal curation.",
    "draft_itinerary": "No draft itinerary composed yet.",
    "budget_audit": "No audit findings yet; compose initial itinerary within budget and protein target.",
    "final_concierge_plan": "",
    "budget_compliant": False,
}


def ensure_default_session_state(state: MutableMapping[str, Any]) -> None:
    """Initialize required session keys so instruction templates never fail on turn 1."""
    for key, default_val in DEFAULT_STATE_TEMPLATE_VALUES.items():
        if key not in state:
            state[key] = list(default_val) if isinstance(default_val, list) else default_val


def update_user_profile_state(
    state: MutableMapping[str, Any],
    *,
    dietary_restrictions: list[str] | None = None,
    daily_protein_goal_g: int | None = None,
    preferred_pace: str | None = None,
    home_airport: str | None = None,
    max_trip_budget_usd: float | None = None,
) -> dict[str, Any]:
    """Save normalized user travel and nutrition preferences under `user:*` keys."""
    ensure_default_session_state(state)

    if dietary_restrictions is not None:
        normalized = sorted({item.strip().lower() for item in dietary_restrictions if item.strip()})
        state[USER_DIETARY_KEY] = normalized
    if daily_protein_goal_g is not None and daily_protein_goal_g > 0:
        state[USER_PROTEIN_GOAL_KEY] = int(daily_protein_goal_g)
    if preferred_pace is not None and preferred_pace.strip():
        state[USER_PACE_KEY] = preferred_pace.strip().lower()
    if home_airport is not None and home_airport.strip():
        state[USER_HOME_AIRPORT_KEY] = home_airport.strip().upper()
    if max_trip_budget_usd is not None and max_trip_budget_usd > 0:
        state[USER_MAX_BUDGET_KEY] = round(float(max_trip_budget_usd), 2)

    return get_user_profile_snapshot(state)


def get_user_profile_snapshot(state: MutableMapping[str, Any]) -> dict[str, Any]:
    """Read current user preferences from session state."""
    ensure_default_session_state(state)
    return {
        "dietary_restrictions": list(state.get(USER_DIETARY_KEY, [])),
        "daily_protein_goal_g": int(state.get(USER_PROTEIN_GOAL_KEY, 100)),
        "preferred_pace": state.get(USER_PACE_KEY, "balanced"),
        "home_airport": state.get(USER_HOME_AIRPORT_KEY, "SFO"),
        "max_trip_budget_usd": float(state.get(USER_MAX_BUDGET_KEY, 2000.0)),
    }


def create_session_service(config: ConciergeConfig = CONFIG) -> Any:
    """Create SessionService (InMemory by default, SQLite/DB when URI is configured)."""
    if config.session_service_uri:
        try:
            from google.adk.sessions import DatabaseSessionService

            LOGGER.info(
                "Initializing DatabaseSessionService",
                extra={"event_data": {"uri_scheme": config.session_service_uri.split(":")[0]}},
            )
            return DatabaseSessionService(db_url=config.session_service_uri)
        except Exception as exc:  # pragma: no cover
            LOGGER.warning(
                "Falling back to InMemorySessionService after DatabaseSessionService error",
                extra={"event_data": {"error": str(exc)}},
            )

    return InMemorySessionService()


def create_memory_service(config: ConciergeConfig = CONFIG) -> Any:
    """Create MemoryService (InMemory locally or Vertex AI Memory Bank in GCP)."""
    if config.agent_engine_id:
        try:
            from google.adk.memory import VertexAiMemoryBankService

            LOGGER.info("Initializing VertexAiMemoryBankService")
            return VertexAiMemoryBankService(agent_engine_id=config.agent_engine_id)
        except Exception as exc:  # pragma: no cover
            LOGGER.warning(
                "Falling back to InMemoryMemoryService after VertexAiMemoryBankService error",
                extra={"event_data": {"error": str(exc)}},
            )

    return InMemoryMemoryService()


def create_concierge_runner(
    agent: Any,
    config: ConciergeConfig = CONFIG,
    session_service: Any | None = None,
    memory_service: Any | None = None,
) -> Runner:
    """Wire root agent with SessionService and MemoryService into an ADK Runner."""
    return Runner(
        agent=agent,
        app_name=config.app_name,
        session_service=session_service or create_session_service(config),
        memory_service=memory_service or create_memory_service(config),
    )
