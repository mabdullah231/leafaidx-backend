from fastapi import APIRouter, HTTPException, Depends
from tortoise.transactions import in_transaction
from tortoise import Tortoise
from typing import Dict
import uuid
router = APIRouter()

@router.get("/chunks/{chunk_id}")
async def get_chunk(chunk_id: str):
    """
    Fetches a chunk from the database using the provided chunk_id using raw SQL.
    """
    conn = Tortoise.get_connection("default")
    result = await conn.execute_query_dict(
        f"""
        SELECT document, cmetadata FROM langchain_pg_embedding 
        WHERE cmetadata->>'chunk_id' = '{chunk_id}';
        """
    )
    
    if not result:
        raise HTTPException(status_code=404, detail="Chunk not found")
    
    return result[0]

@router.delete("/chunks/{chunk_id}")
async def delete_chunk(chunk_id: str):
    """
    Deletes a chunk from the langchain_pg_embedding table using the provided chunk_id.
    """
    onn = Tortoise.get_connection("default")

    async with in_transaction() as conn:
        result = await conn.execute_query(
            """
            DELETE FROM langchain_pg_embedding 
            WHERE cmetadata->>'chunk_id' = %s
            """, [chunk_id]
        )
    
    if result[1] == 0:
        raise HTTPException(status_code=404, detail="Chunk not found")
    
    return {"success": True, "detail": "Chunk deleted successfully"}

@router.get("/update_chunks")
async def update_all_chunks():
    """
    Fetches all records and adds a chunk_id if it does not exist.
    """
    conn = Tortoise.get_connection("default")
    
    # Fetch records where chunk_id is missing
    records = await conn.execute_query_dict(
        """
        SELECT id FROM langchain_pg_embedding
        WHERE cmetadata->>'chunk_id' IS NULL;
        """
    )
    
    if not records:
        return {"success": True, "detail": "No records needed updating."}
    
    for record in records:
        new_chunk_id = str(uuid.uuid4())
        await conn.execute_query(
            """
            UPDATE langchain_pg_embedding 
            SET cmetadata = jsonb_set(cmetadata, '{chunk_id}', $1)
            WHERE id = $2;
            """, [f'"{new_chunk_id}"', record['id']]
        )
    
    return {"success": True, "detail": f"Updated {len(records)} records with missing chunk_id."}
