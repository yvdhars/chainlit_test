import asyncpg
import uuid

DB_URI = "postgresql://localhost:1234567890@localhost:5432/langgraph_db"


async def get_conn():
    return await asyncpg.connect(DB_URI)


async def init_db():
    conn = await get_conn()

    await conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY
    );
    """)

    await conn.execute("""
    CREATE TABLE IF NOT EXISTS chat_threads (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        title TEXT,
        is_archived BOOLEAN DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    await conn.execute("""
    CREATE TABLE IF NOT EXISTS chat_messages (
        id SERIAL PRIMARY KEY,
        thread_id TEXT,
        role TEXT,
        content TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    await conn.close()


async def create_thread(user_id, title):
    conn = await get_conn()
    thread_id = str(uuid.uuid4())

    await conn.execute(
        "INSERT INTO chat_threads (id, user_id, title) VALUES ($1,$2,$3)",
        thread_id, user_id, title
    )

    await conn.close()
    return thread_id


async def save_message(thread_id, role, content):
    conn = await get_conn()

    await conn.execute(
        "INSERT INTO chat_messages (thread_id, role, content) VALUES ($1,$2,$3)",
        thread_id, role, content
    )

    await conn.close()


async def get_user_threads(user_id):
    conn = await get_conn()

    rows = await conn.fetch(
        """SELECT id, title FROM chat_threads
           WHERE user_id=$1 AND is_archived=FALSE
           ORDER BY created_at DESC""",
        user_id
    )

    await conn.close()
    return rows


async def archive_chat(thread_id):
    conn = await get_conn()
    await conn.execute(
        "UPDATE chat_threads SET is_archived=TRUE WHERE id=$1",
        thread_id
    )
    await conn.close()


async def delete_chat(thread_id):
    conn = await get_conn()
    await conn.execute("DELETE FROM chat_messages WHERE thread_id=$1", thread_id)
    await conn.execute("DELETE FROM chat_threads WHERE id=$1", thread_id)
    await conn.close()