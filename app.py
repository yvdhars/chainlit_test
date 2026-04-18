import chainlit as cl
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from graph import build_graph
from db import *
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver

checkpointer = MemorySaver()
graph = build_graph(checkpointer)
DB_URI = "postgresql://localhost:1234567890@localhost:5432/langgraph_db"

llm = ChatOpenAI(model="gpt-4.1-nano")

# checkpointer = AsyncPostgresSaver.from_conn_string(DB_URI)
# graph = build_graph(checkpointer)


# ---------------- AUTH ----------------
@cl.password_auth_callback
def auth(username: str, password: str):
    return cl.User(identifier=username)


# ---------------- TITLE ----------------
async def generate_title(text):
    res = await llm.ainvoke(f"Give short title: {text}")
    return res.content.strip()


# ---------------- START ----------------
@cl.on_chat_start
async def start():
    await init_db()

    user = cl.user_session.get("user")
    cl.user_session.set("user_id", user.identifier)

    chats = await get_user_threads(user.identifier)

    actions = [
        cl.Action(name=c["id"], value=c["id"], label=c["title"])
        for c in chats
    ]

    await cl.Message(content="Your chats:", actions=actions).send()


# ---------------- SWITCH CHAT ----------------
@cl.action_callback("*")
async def switch_chat(action):
    cl.user_session.set("thread_id", action.value)
    await cl.Message(content="Switched chat").send()


# ---------------- MAIN MESSAGE ----------------
@cl.on_message
async def handle_message(message: cl.Message):
    user_id = cl.user_session.get("user_id")
    thread_id = cl.user_session.get("thread_id")
    awaiting_feedback = cl.user_session.get("awaiting_feedback", False)

    config = {"configurable": {"thread_id": thread_id}}

    # ---------------- FEEDBACK FLOW ----------------
    if awaiting_feedback:
        result = await graph.ainvoke(
            {"feedback": message.content},
            config={**config, "resume": True}  # 🔥 IMPORTANT
        )

        await cl.Message(content=result["response"]).send()

        await save_message(thread_id, "assistant", result["response"])

        cl.user_session.set("awaiting_feedback", False)
        return

    # ---------------- NORMAL FLOW ----------------
    if not thread_id:
        title = await generate_title(message.content)
        thread_id = await create_thread(user_id, title)
        cl.user_session.set("thread_id", thread_id)

    await save_message(thread_id, "user", message.content)

    msg = cl.Message(content="")

    async for chunk in graph.astream(
        {"user_input": message.content},
        config=config
    ):
        if "response" in chunk:
            await msg.stream_token(chunk["response"])

    await msg.send()

    await save_message(thread_id, "assistant", msg.content)

    # 🔥 SET FLAG: next message is feedback
    cl.user_session.set("awaiting_feedback", True)



# ---------------- DELETE / ARCHIVE ----------------
@cl.action_callback("delete")
async def delete(action):
    await delete_chat(action.value)
    await cl.Message(content="Deleted").send()


@cl.action_callback("archive")
async def archive(action):
    await archive_chat(action.value)
    await cl.Message(content="Archived").send()