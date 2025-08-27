from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "ai_config" (
    "id" SERIAL NOT NULL PRIMARY KEY,
    "api_key" VARCHAR(255) NOT NULL,
    "model_name" VARCHAR(255) NOT NULL
);"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "ai_config";"""
