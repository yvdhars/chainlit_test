from typing import TypedDict, Optional
from langgraph.graph import StateGraph
from langgraph.types import interrupt
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-4.1-nano")


class AgentState(TypedDict):
    user_input: str
    response: Optional[str]
    feedback: Optional[str]


async def generate(state: AgentState):
    res = await llm.ainvoke(state["user_input"])
    return {"response": res.content}


async def human_feedback(state: AgentState):
    feedback = interrupt("Provide feedback")
    return {"feedback": feedback}


async def refine(state: AgentState):
    if state.get("feedback"):
        prompt = f"""
        Improve this response:
        {state['response']}
        Feedback: {state['feedback']}
        """
        res = await llm.ainvoke(prompt)
        return {"response": res.content}
    return state


def build_graph(checkpointer):
    builder = StateGraph(AgentState)

    builder.add_node("generate", generate)
    builder.add_node("human", human_feedback)
    builder.add_node("refine", refine)

    builder.set_entry_point("generate")

    builder.add_edge("generate", "human")
    builder.add_edge("human", "refine")

    return builder.compile(checkpointer=checkpointer)