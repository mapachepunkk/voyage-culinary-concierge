"""Zero-dependency test harness fallback when `google-adk` is not installed locally.

In CI/CD or virtual environments where `google-adk` is installed, this module
does nothing (`install_adk_shim_if_needed()` returns immediately) so tests run
against the real ADK classes.
"""

from __future__ import annotations

import sys
import types as py_types
from dataclasses import dataclass, field
from typing import Any


def install_adk_shim_if_needed() -> bool:
    """Install lightweight `google.adk` / `google.genai` stand-ins iff missing."""
    try:
        import google.adk  # noqa: F401

        return False
    except ImportError:
        pass

    @dataclass
    class EventActions:
        escalate: bool = False

    @dataclass
    class FakeToolConfirmation:
        confirmed: bool = False
        payload: dict[str, Any] | None = None

    @dataclass
    class FakeToolContext:
        state: dict[str, Any] = field(default_factory=dict)
        actions: EventActions = field(default_factory=EventActions)
        tool_confirmation: FakeToolConfirmation | None = None
        requested_confirmation: dict[str, Any] | None = None

        def request_confirmation(
            self,
            *,
            hint: str = "",
            payload: dict[str, Any] | None = None,
        ) -> None:
            self.requested_confirmation = {"hint": hint, "payload": payload}

    @dataclass
    class FakeCallbackContext:
        state: dict[str, Any] = field(default_factory=dict)
        agent_name: str = "voyage_culinary_concierge"
        invocation_id: str = "inv-synthetic-001"
        memory_saved: bool = False

        async def add_session_to_memory(self) -> None:
            self.memory_saved = True

    @dataclass
    class BaseTool:
        name: str = "fake_tool"

    @dataclass
    class FunctionTool(BaseTool):
        func: Any = None
        require_confirmation: Any = False
        name: str = field(init=False)

        def __post_init__(self) -> None:
            self.name = getattr(self.func, "__name__", "function_tool")

    @dataclass
    class AgentTool(BaseTool):
        agent: Any = None
        name: str = field(init=False)

        def __post_init__(self) -> None:
            self.name = getattr(self.agent, "name", "agent_tool")

    def load_memory(query: str) -> dict[str, Any]:
        """Stub for ADK built-in load_memory tool."""
        return {"status": "success", "memories": [], "query": query}

    @dataclass
    class LlmAgent:
        name: str
        model: str = "gemini-2.5-flash"
        description: str = ""
        instruction: str = ""
        tools: list[Any] = field(default_factory=list)
        sub_agents: list[Any] = field(default_factory=list)
        output_key: str | None = None
        before_agent_callback: Any = None
        after_agent_callback: Any = None
        before_model_callback: Any = None
        after_model_callback: Any = None
        before_tool_callback: Any = None
        after_tool_callback: Any = None

    @dataclass
    class SequentialAgent:
        name: str
        description: str = ""
        sub_agents: list[Any] = field(default_factory=list)
        before_agent_callback: Any = None
        after_agent_callback: Any = None

    @dataclass
    class ParallelAgent:
        name: str
        description: str = ""
        sub_agents: list[Any] = field(default_factory=list)
        before_agent_callback: Any = None
        after_agent_callback: Any = None

    @dataclass
    class LoopAgent:
        name: str
        description: str = ""
        sub_agents: list[Any] = field(default_factory=list)
        max_iterations: int = 3
        before_agent_callback: Any = None
        after_agent_callback: Any = None

    class InMemorySessionService:
        pass

    class InMemoryMemoryService:
        pass

    @dataclass
    class Runner:
        agent: Any
        app_name: str
        session_service: Any
        memory_service: Any = None

    @dataclass
    class Part:
        text: str = ""

        @classmethod
        def from_text(cls, *, text: str) -> Part:
            return cls(text=text)

    @dataclass
    class Content:
        role: str = "user"
        parts: list[Part] = field(default_factory=list)

    @dataclass
    class LlmRequest:
        contents: list[Content] = field(default_factory=list)

    @dataclass
    class LlmResponse:
        content: Content | None = None
        usage_metadata: Any = None

    def _register(mod_name: str, **attrs: Any) -> py_types.ModuleType:
        mod = py_types.ModuleType(mod_name)
        for key, val in attrs.items():
            setattr(mod, key, val)
        sys.modules[mod_name] = mod
        return mod

    google_pkg = sys.modules.get("google") or _register("google")
    genai_types = _register("google.genai.types", Part=Part, Content=Content)
    genai_pkg = _register("google.genai", types=genai_types)
    setattr(google_pkg, "genai", genai_pkg)

    adk_agents = _register(
        "google.adk.agents",
        Agent=LlmAgent,
        LlmAgent=LlmAgent,
        SequentialAgent=SequentialAgent,
        ParallelAgent=ParallelAgent,
        LoopAgent=LoopAgent,
    )
    _register("google.adk.agents.callback_context", CallbackContext=FakeCallbackContext)
    _register("google.adk.models", LlmRequest=LlmRequest, LlmResponse=LlmResponse)
    _register("google.adk.models.llm_request", LlmRequest=LlmRequest)
    _register("google.adk.models.llm_response", LlmResponse=LlmResponse)
    _register(
        "google.adk.tools",
        load_memory=load_memory,
        AgentTool=AgentTool,
        BaseTool=BaseTool,
        FunctionTool=FunctionTool,
    )
    _register("google.adk.tools.base_tool", BaseTool=BaseTool)
    _register("google.adk.tools.function_tool", FunctionTool=FunctionTool)
    _register("google.adk.tools.tool_context", ToolContext=FakeToolContext)
    _register("google.adk.tools.agent_tool", AgentTool=AgentTool)
    _register("google.adk.sessions", InMemorySessionService=InMemorySessionService)
    _register("google.adk.memory", InMemoryMemoryService=InMemoryMemoryService)
    _register("google.adk.runners", Runner=Runner)
    adk_root = _register("google.adk", agents=adk_agents)
    setattr(google_pkg, "adk", adk_root)
    return True
