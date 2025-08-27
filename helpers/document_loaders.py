from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from helpers.pgvector import setup_vector_store
from models.document import Document
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains.summarize import load_summarize_chain
from langchain_core.documents import Document as LangchainDocument
from models.ai import AI_Config
import uuid
from langchain_core.prompts import PromptTemplate

text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)

async def background_pdf_reader(userId: int, filePath, fileName):
    try:
        loader = PyPDFLoader(filePath)
        documents = await loader.aload()
        api = await AI_Config.first()
        
        llm = ChatGoogleGenerativeAI(
            google_api_key=api.api_key,
            model=api.model_name,
            temperature=0.3
        )
        
        summary_chain = load_summarize_chain(llm=llm)
        document_summary = await summary_chain.ainvoke({"input_documents": documents})
        
        summary_document = LangchainDocument(
            page_content=document_summary['output_text'],
            metadata={
                "id": str(uuid.uuid4()),
                "user_id": userId,
                "document_type": "summary",
                "parent_document_id": document.id
            }
        )
        
        document = await Document.create(name=fileName, user_id=userId, path=filePath)
        splitted_documents = await text_splitter.atransform_documents(documents)
        
        for single_document in splitted_documents:
            single_document.metadata["user_id"] = userId
            single_document.metadata["file_name"] = fileName
            
        vector_store = await setup_vector_store()
        embeddings = await vector_store.aadd_documents(splitted_documents)
        await vector_store.aadd_documents([summary_document], ids=[summary_document.metadata["id"]])
        
    except Exception as e:
        print(f"Background task error: {e}")

def get_splited_text_for_llm(text: str):
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=400, chunk_overlap=50)
    return text_splitter.split_text(text)


async def generate_conversational_summary(docs, api_key, model_name):
    # Adjusted prompt for creating simplified summaries
    map_template = """
    You are a conversational assistant. Your task is to summarize the content of the following document for use in an ongoing conversation. 
    The summary should focus on:
    1. Key points and actionable information relevant for a conversation.
    2. Avoid unnecessary technical jargon, but retain relevant details that help with context.
    3. Provide contextually appropriate insights and references, focusing on maintaining conversation flow.
    4. Keep the summary brief, capturing the essence of the text without overwhelming the user.
    
    TEXT: {text}
    
    CONVERSATIONAL SUMMARY:
    """
    map_prompt = PromptTemplate(template=map_template, input_variables=["text"])
    
    # Simplified combining summary prompt for coherent conversations
    combine_template = """
    You are a conversational assistant. Below are summarized sections from a document.
    Your task is to combine them into a single summary that is:
    1. Concise and easy to understand.
    2. Focused on providing the most useful information for continuing the conversation.
    3. Retaining just the essential context and avoiding overwhelming technical details.
    
    SECTION SUMMARIES:
    {text}
    
    COMPREHENSIVE CONVERSATIONAL SUMMARY:
    """
    combine_prompt = PromptTemplate(template=combine_template, input_variables=["text"])
    
    # Set up the Google Generative AI embeddings model (focus on conversational tone)
    llm = ChatGoogleGenerativeAI(
        google_api_key=api_key,
        model=model_name,  # Keep model as "gemini-2.0-flash" or another conversational model
        temperature=0.3
    )
    
    # Initialize the summarization chain
    summary_chain = load_summarize_chain(
        llm,
        chain_type="map_reduce",
        map_prompt=map_prompt,
        combine_prompt=combine_prompt,
        verbose=True
    )
    
    # Generate the conversational summary
    summary = await summary_chain.ainvoke(docs)
    return summary['output_text']