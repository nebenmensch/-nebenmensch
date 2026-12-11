import os
import asyncpg


DATABASE_URL = os.getenv("DATABASE_URL")


async def create_pool():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured")

    return await asyncpg.create_pool(DATABASE_URL)


async def initialize_database(pool):
    async with pool.acquire() as connection:
        await connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                telegram_id BIGINT PRIMARY KEY,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS messages (
                id BIGSERIAL PRIMARY KEY,
                telegram_id BIGINT NOT NULL
                    REFERENCES users(telegram_id)
                    ON DELETE CASCADE,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS memories (
                id BIGSERIAL PRIMARY KEY,
                telegram_id BIGINT NOT NULL
                    REFERENCES users(telegram_id)
                    ON DELETE CASCADE,
                content TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );

            CREATE INDEX IF NOT EXISTS messages_user_idx
                ON messages(telegram_id, created_at DESC);

            CREATE INDEX IF NOT EXISTS memories_user_idx
                ON memories(telegram_id);
        """)


async def save_message(pool, telegram_id, role, content):
    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO users (telegram_id)
            VALUES ($1)
            ON CONFLICT (telegram_id) DO NOTHING
            """,
            telegram_id,
        )

        await connection.execute(
            """
            INSERT INTO messages (telegram_id, role, content)
            VALUES ($1, $2, $3)
            """,
            telegram_id,
            role,
            content,
        )


async def get_recent_messages(pool, telegram_id, limit=20):
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT role, content
            FROM messages
            WHERE telegram_id = $1
            ORDER BY created_at DESC, id DESC
            LIMIT $2
            """,
            telegram_id,
            limit,
        )

    return [
        {"role": row["role"], "content": row["content"]}
        for row in reversed(rows)
    ]


async def save_memory(pool, telegram_id, content):
    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO users (telegram_id)
            VALUES ($1)
            ON CONFLICT (telegram_id) DO NOTHING
            """,
            telegram_id,
        )

        await connection.execute(
            """
            INSERT INTO memories (telegram_id, content)
            VALUES ($1, $2)
            """,
            telegram_id,
            content,
        )


async def get_memories(pool, telegram_id):
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT content
            FROM memories
            WHERE telegram_id = $1
            ORDER BY created_at DESC
            """,
            telegram_id,
        )

    return [row["content"] for row in rows]
