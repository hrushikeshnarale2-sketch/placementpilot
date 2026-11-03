"""Run a tool-calling (ReAct) sub-agent with LangChain v1 `create_agent`."""

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage

from app.core.logging import get_logger
from app.graph.context import final_reply, tool_outputs

log = get_logger(__name__)

AGENT_RECURSION_LIMIT = 16  # caps tool-call loops inside one agent run


def run_tool_agent(name: str, system_prompt: str, tools: list, messages: list[BaseMessage],
                   model=None) -> tuple[AIMessage, dict[str, dict], list[str]]:
    """Run the agent on the conversation and return (final reply, tool outputs by name, tools called).

    Only the final reply goes back into the shared state; intermediate tool calls stay inside
    the agent run, so the supervisor and later agents see a short, clean history.
    """
    if model is None:
        from app.core.llm import get_llm

        model = get_llm("agent")
    agent = create_agent(model, tools, system_prompt=system_prompt, name=f"{name}_agent")
    try:
        result = agent.invoke({"messages": messages}, config={"recursion_limit": AGENT_RECURSION_LIMIT})
    except Exception as exc:  # noqa: BLE001 - explain instead of crashing the whole turn
        log.error("%s agent failed: %s", name, exc)
        return AIMessage(content=f"Sorry, the {name} step failed ({exc}). Please try again.", name=name), {}, []
    run = result["messages"][len(messages):]
    called = [tc["name"] for m in run if isinstance(m, AIMessage) for tc in m.tool_calls]
    return final_reply(run, name), tool_outputs(run), called
