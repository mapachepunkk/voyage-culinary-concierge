"""Agent graph definitions for Voyage & Culinary Concierge."""

from __future__ import annotations

from google.adk.agents import LlmAgent, LoopAgent, ParallelAgent, SequentialAgent
from google.adk.tools import load_memory
from google.adk.tools.agent_tool import AgentTool

from .callbacks import (
    after_agent_hook,
    after_model_telemetry,
    after_tool_telemetry,
    before_agent_hook,
    before_model_guardrail,
    before_tool_guardrail,
)
from .config import CONFIG
from .tools import (
    approve_itinerary,
    curate_meal_and_dining_plan,
    estimate_trip_budget,
    get_concierge_preferences,
    save_concierge_preferences,
    search_accommodations,
    search_destinations_and_flights,
)

MODEL_ID = CONFIG.model_name

COMMON_LLM_CALLBACKS = {
    "before_agent_callback": before_agent_hook,
    "after_agent_callback": after_agent_hook,
    "before_model_callback": before_model_guardrail,
    "after_model_callback": after_model_telemetry,
    "before_tool_callback": before_tool_guardrail,
    "after_tool_callback": after_tool_telemetry,
}

# Wrapped as an AgentTool so both the root agent and final presenter can reuse it.
packing_prep_specialist = LlmAgent(
    name="packing_prep_specialist",
    model=MODEL_ID,
    description=(
        "Generates a climate-aware packing list and high-protein vegetarian travel "
        "snack/kitchenette prep notes for a destination and trip length."
    ),
    instruction=(
        "You handle packing and healthy travel-food prep lists. "
        "Given destination climate details, trip duration, and dietary preferences, return:\n"
        "1. Capsule wardrobe and weather gear (at most 6 items).\n"
        "2. Portable vegetarian protein snacks for flights/day-trips (like roasted edamame, "
        "seeds, single-serve protein packets) plus quick room kitchenette breakfast ideas."
    ),
    **COMMON_LLM_CALLBACKS,
)

packing_specialist_tool = AgentTool(agent=packing_prep_specialist)

travel_logistics_researcher = LlmAgent(
    name="travel_logistics_researcher",
    model=MODEL_ID,
    description="Looks up flights, kitchenette-friendly lodging, and local highlights.",
    instruction=(
        "You research flights and lodging.\n"
        "Saved profile defaults: origin={user:home_airport}, pace={user:preferred_pace}, "
        "default budget=${user:max_trip_budget_usd}.\n"
        "1. Call `search_destinations_and_flights` for the target city and budget.\n"
        "2. Call `search_accommodations` for the stay length (cap nightly rate around 35% "
        "of total budget divided by nights, preferring 'kitchenette' so the traveler can "
        "store yogurt, tofu, eggs, and protein staples).\n"
        "3. Summarize both the saver and comfort options with exact USD prices."
    ),
    tools=[search_destinations_and_flights, search_accommodations],
    output_key="travel_options",
    **COMMON_LLM_CALLBACKS,
)

culinary_nutrition_researcher = LlmAgent(
    name="culinary_nutrition_researcher",
    model=MODEL_ID,
    description="Curates healthy, high-protein vegetarian dining and grocery staples.",
    instruction=(
        "You curate healthy, whole-food vegetarian meals that hit daily protein targets "
        "instead of carb-heavy tourist fare.\n"
        "Saved dietary tags: {user:dietary_restrictions}. "
        "Daily protein goal: {user:daily_protein_goal_g}g.\n"
        "1. Call `curate_meal_and_dining_plan` for the city, trip days, and dietary tags.\n"
        "2. Summarize daily dining picks, kitchenette grocery staples, estimated daily "
        "protein grams vs target, and daily food cost in USD."
    ),
    tools=[curate_meal_and_dining_plan],
    output_key="culinary_plan",
    **COMMON_LLM_CALLBACKS,
)

# Travel lookup and nutrition curation don't depend on each other, so run concurrently.
parallel_discovery_crew = ParallelAgent(
    name="parallel_discovery_crew",
    description="Runs flight/hotel lookup and vegetarian protein meal curation in parallel.",
    sub_agents=[travel_logistics_researcher, culinary_nutrition_researcher],
    before_agent_callback=before_agent_hook,
    after_agent_callback=after_agent_hook,
)

itinerary_composer = LlmAgent(
    name="itinerary_composer",
    model=MODEL_ID,
    description="Drafts a day-by-day itinerary from travel, nutrition, and audit notes.",
    instruction=(
        "Combine the research notes into a practical day-by-day travel and nutrition draft:\n"
        "- Travel options:\n{travel_options}\n"
        "- Culinary & protein plan:\n{culinary_plan}\n"
        "- Audit notes:\n{budget_audit}\n\n"
        "If audit notes flag a budget overrun, switch to the saver flight or lower-cost "
        "kitchenette studio from Travel options and trim paid activities until the total fits. "
        "Keep daily protein targets intact. State exact USD numbers for flight, nightly hotel "
        "rate, nights, daily food, and activities."
    ),
    output_key="draft_itinerary",
    **COMMON_LLM_CALLBACKS,
)

budget_and_dietary_auditor = LlmAgent(
    name="budget_and_dietary_auditor",
    model=MODEL_ID,
    description="Audits total trip cost, vegetarian compliance, and daily protein goals.",
    instruction=(
        "Audit the current draft itinerary:\n{draft_itinerary}\n\n"
        "Saved dietary rules: {user:dietary_restrictions}, target={user:daily_protein_goal_g}g/day. "
        "Default max budget if unspecified in prompt: ${user:max_trip_budget_usd}.\n"
        "1. Call `estimate_trip_budget` with the draft's exact flight cost, hotel nightly rate, "
        "nights, daily food cost, activities estimate, and max budget.\n"
        "2. If `within_budget` is True and vegetarian + protein goals are covered, call "
        "`approve_itinerary` to exit the loop.\n"
        "3. If over budget, do not approve; write clear notes on how much USD needs to be cut."
    ),
    tools=[estimate_trip_budget, approve_itinerary],
    output_key="budget_audit",
    **COMMON_LLM_CALLBACKS,
)

itinerary_refinement_loop = LoopAgent(
    name="itinerary_refinement_loop",
    description="Revises the draft itinerary until budget, vegetarian, and protein checks pass.",
    sub_agents=[itinerary_composer, budget_and_dietary_auditor],
    max_iterations=CONFIG.max_loop_iterations,
    before_agent_callback=before_agent_hook,
    after_agent_callback=after_agent_hook,
)

concierge_presenter = LlmAgent(
    name="concierge_presenter",
    model=MODEL_ID,
    description="Compiles the final itinerary, macros/protein summary, budget, and packing list.",
    instruction=(
        "Using the approved draft ({draft_itinerary}) and budget check ({budget_audit}):\n"
        "1. Call `packing_prep_specialist` to get a short packing and travel-protein snack list.\n"
        "2. Return a clean markdown itinerary with:\n"
        "   - Flight and kitchenette lodging summary\n"
        "   - Day-by-day schedule with healthy vegetarian meals & daily protein estimates\n"
        "   - Itemized budget table (including the 8% buffer)\n"
        "   - Packing and kitchenette prep list."
    ),
    tools=[packing_specialist_tool],
    output_key="final_concierge_plan",
    **COMMON_LLM_CALLBACKS,
)

concierge_planning_pipeline = SequentialAgent(
    name="concierge_planning_pipeline",
    description="Runs parallel discovery, iterative budget/nutrition validation, and formatting.",
    sub_agents=[
        parallel_discovery_crew,
        itinerary_refinement_loop,
        concierge_presenter,
    ],
    before_agent_callback=before_agent_hook,
    after_agent_callback=after_agent_hook,
)

root_agent = LlmAgent(
    name="voyage_culinary_concierge",
    model=MODEL_ID,
    description=(
        "Travel and nutrition concierge for vegetarians following a healthy, high-protein "
        "diet while keeping trips on budget."
    ),
    instruction=(
        "You are Voyage & Culinary Concierge, built for travelers who eat vegetarian, follow "
        "a healthy high-protein diet, and want realistic trip budgets (covering a synthetic "
        "catalog for Kyoto, Lisbon, and Oaxaca).\n\n"
        "Routing rules:\n"
        "1. When the user gives dietary rules, daily protein goals, preferred pace, home "
        "airport, or budget limits, save them with `save_concierge_preferences`. Use "
        "`get_concierge_preferences` or `load_memory` when asked what you remember.\n"
        "2. For multi-day trip and meal planning in Kyoto, Lisbon, or Oaxaca, save any new "
        "preferences first and delegate to `concierge_planning_pipeline`.\n"
        "3. For standalone packing or travel-snack questions, call `packing_prep_specialist`.\n"
        "4. If asked for another city, let the user know the demo catalog currently covers "
        "Kyoto, Lisbon, and Oaxaca."
    ),
    tools=[
        save_concierge_preferences,
        get_concierge_preferences,
        load_memory,
        packing_specialist_tool,
    ],
    sub_agents=[concierge_planning_pipeline],
    **COMMON_LLM_CALLBACKS,
)

try:
    from google.adk.apps import App
    from google.adk.plugins.logging_plugin import LoggingPlugin

    app = App(
        name=CONFIG.app_name,
        root_agent=root_agent,
        plugins=[LoggingPlugin()],
    )
except ImportError:  # pragma: no cover
    app = None  # type: ignore[assignment]
