
import os
from uuid import UUID

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.tools import tool
from langgraph.prebuilt import create_react_agent
from sqlalchemy import inspect

from backend.database import engine
from backend.agents.sql_tool import analyze_dataset
from backend.rag.response import generate_response

from backend.redis_client import (
    create_cache_key,
    get_cached_answer,
    cache_answer
)


# --------------------------------------------------
# ENVIRONMENT SETTINGS
# --------------------------------------------------

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is missing from .env file")


# --------------------------------------------------
# PROJECT SETTINGS
# --------------------------------------------------

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )
)

UPLOAD_FOLDER = os.path.join(
    BASE_DIR,
    "uploads"
)

SUPPORTED_EXTENSIONS = [
    ".pdf",
    ".csv",
    ".xlsx",
    ".xls",
    ".json",
    ".tsv"
]


# --------------------------------------------------
# GROQ MODEL
# --------------------------------------------------

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)


# --------------------------------------------------
# SQL ANALYSIS TOOL
# --------------------------------------------------

@tool
def sql_analysis(question: str, file_id: str):
    """
    Analyze uploaded CSV, Excel, JSON or TSV datasets
    using PostgreSQL and SQL queries.
    """

    result = analyze_dataset(
        question,
        file_id
    )

    if isinstance(result, dict):

        analysis = result.get(
            "analysis",
            result.get("answer", str(result))
        )

        sql_query = result.get(
            "sql_query",
            result.get("query", "")
        )

        return (
            f"Analysis:\n{analysis}\n\n"
            f"SQL Query:\n{sql_query}"
        )

    return str(result)


# --------------------------------------------------
# PDF DOCUMENT ANALYSIS TOOL
# --------------------------------------------------

@tool
def document_analysis(question: str, file_id: str):
    """
    Answer questions about uploaded PDF documents
    using RAG and document retrieval.
    """

    answer, sources = generate_response(
        question,
        file_id
    )

    if sources:

        source_text = ", ".join(
            str(page) for page in sources
        )

        return (
            f"Answer:\n{answer}\n\n"
            f"Source PDF Pages: {source_text}"
        )

    return answer


# --------------------------------------------------
# IDENTIFY UPLOADED FILE
# --------------------------------------------------


def get_file_extension(file_id):

    # First check the uploaded file
    for extension in SUPPORTED_EXTENSIONS:

        file_path = os.path.join(
            UPLOAD_FOLDER,
            file_id + extension
        )

        if os.path.isfile(file_path):
            return extension

    # If the original file is unavailable,
    # check whether the dataset exists in PostgreSQL.
    try:

        table_name = "dataset_" + UUID(file_id).hex

        if inspect(engine).has_table(table_name):
            return ".dataset"

    except Exception as error:

        print("Dataset existence check failed:", error)

    return None



# --------------------------------------------------
# MAIN AI AGENT
# --------------------------------------------------

def run_agent(question, file_id):

    # Validate question
    if not question or not question.strip():
        raise ValueError("Please enter a question")

    # Validate file ID
    try:
        UUID(file_id)

    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid file ID")

    # Identify uploaded file
    extension = get_file_extension(file_id)

    if extension is None:
        raise ValueError(
            "Uploaded file not found. Please upload the file again."
        )

    # --------------------------------------------------
    # CHECK REDIS CACHE
    # --------------------------------------------------

    cache_key = create_cache_key(
        file_id,
        question
    )

    cached_answer = get_cached_answer(
        cache_key
    )

    if cached_answer:
        print("Returning answer from Redis cache")
        return cached_answer

    # --------------------------------------------------
    # SELECT THE CORRECT TOOL
    # --------------------------------------------------

    if extension == ".pdf":

        selected_tools = [
            document_analysis
        ]

        system_prompt = (
            "You are a business document analysis assistant. "
            "Use the document_analysis tool to answer questions "
            "about the uploaded PDF. Base your answer on the "
            "retrieved document content. Do not invent information."
        )

    else:

        selected_tools = [
            sql_analysis
        ]

        system_prompt = (
            "You are a business data analysis assistant. "
            "Use the sql_analysis tool to answer questions "
            "about the uploaded structured dataset. "
            "Base your answer on the database results. "
            "Do not invent values or results."
        )

    # --------------------------------------------------
    # CREATE LANGGRAPH AGENT
    # --------------------------------------------------

    agent = create_react_agent(
        llm,
        selected_tools,
        prompt=system_prompt
    )

    # --------------------------------------------------
    # EXECUTE AGENT
    # --------------------------------------------------

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        f"Question: {question}\n"
                        f"Uploaded File ID: {file_id}"
                    )
                }
            ]
        },
        config={
            "recursion_limit": 10
        }
    )

    # Get final response
    messages = result.get("messages", [])

    if not messages:
        raise ValueError(
            "The AI agent did not return an answer"
        )

    answer = messages[-1].content

    if not answer:
        raise ValueError(
            "Unable to generate an answer"
        )

    # --------------------------------------------------
    # SAVE ANSWER IN REDIS CACHE
    # --------------------------------------------------

    cache_answer(
        cache_key,
        answer
    )

    return answer
