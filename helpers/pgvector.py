import asyncpg
import os
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_postgres import PGVector
from models.ai import AI_Config

# Function to ensure PGVector extension is created in the database using asyncpg
async def create_pgvector_extension():
    try:
        # Use the original DATABASE_URL for asyncpg (without modification)
        connection_url = os.getenv("DATABASE_URL")
        
        # Establish an asyncpg connection
        conn = await asyncpg.connect(connection_url)
        
        # Execute the CREATE EXTENSION SQL command
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        print("PGVector extension created successfully (if not already present).")
        
        # Close the connection
        await conn.close()
    except Exception as e:
        print(f"Error while creating PGVector extension: {e}")
        raise

# Function to set up the vector store
async def setup_vector_store():
    try:
        # Fetch the API key from AI_Config model
        api = await AI_Config.filter().first()
        # print(f"API Key: {api.api_key}")  # Print API key to verify it's correct

        # Database connection setup
        original_url = os.getenv("DATABASE_URL")
        
        # For asyncpg extension creation, use original URL
        await create_pgvector_extension()

        # For PGVector async mode, we need asyncpg format
        if original_url.startswith("postgres://"):
            # Convert postgres:// to postgresql+asyncpg:// for async PGVector
            pgvector_url = original_url.replace("postgres://", "postgresql+asyncpg://")
        elif original_url.startswith("postgresql://"):
            # Convert postgresql:// to postgresql+asyncpg:// for async PGVector
            pgvector_url = original_url.replace("postgresql://", "postgresql+asyncpg://")
        else:
            pgvector_url = original_url
            
        print(f"Using database for PGVector: {pgvector_url}")

        # Initialize the Google API embeddings model with your API key
        # Use the correct embedding model name
        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/embedding-001", 
            api_key=api.api_key
        )
        print("Embeddings model initialized.")

        # Set up the PGVector instance to store embeddings in PostgreSQL
        vector_store = PGVector(
            connection=pgvector_url,  # Use asyncpg format for async mode
            embeddings=embeddings,
            collection_name="pdf_collection",
            use_jsonb=True,
            async_mode=True,
            create_extension=False  # We already created the extension
        )
        print("Vector store initialized.")

        return vector_store

    except Exception as e:
        print(f"Error during vector store setup: {e}")
        raise