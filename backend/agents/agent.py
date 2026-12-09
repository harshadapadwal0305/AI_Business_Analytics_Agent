
import os
from uuid import UUID

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.tools import tool
from langgraph.prebuilt import create_react_agent

from backend.agents.sql_tool import analyze_dataset
from backend.rag.response import generate_response

from backend.redis_client import (
    create_cache_key,
    get_cached_answer,
    cache_answer
)


load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    raise ValueError("GROQ_API_KEY is missing from .env file")


# Initialize the LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)


# Tool 1: Structured dataset analysis
@tool
def sql_analysis(question: str, file_id: str) -> str:
    """
    Analyze CSV, Excel, JSON and TSV datasets
    using SQL queries.
    """

    answer, sql_query = analyze_dataset(
        question,
        file_id
    )

    return (
        f"Analysis:\n{answer}\n\n"
        f"SQL Query:\n{sql_query}"
    )


# Tool 2: PDF document analysis using RAG
@tool
def document_analysis(question: str, file_id: str) -> str:
    """
    Analyze uploaded PDF documents using RAG.
    """

    answer, sources = generate_response(
        question,
        file_id
    )

    return (
        f"Answer:\n{answer}\n\n"
        f"Source PDF Pages:\n{sources}"
    )


# Identify the uploaded file type
def get_file_extension(file_id):

    supported_extensions = [
        ".pdf",
        ".csv",
        ".xlsx",
        ".xls",
        ".json",
        ".tsv"
    ]

    for extension in supported_extensions:

        file_path = os.path.join(
            "uploads",
            file_id + extension
        )

        if os.path.isfile(file_path):
            return extension

    raise ValueError(
        "Uploaded file not found. Please upload the file again."
    )


# Run the agent
def run_agent(question, file_id):

    if not question or not question.strip():
        raise ValueError("Please enter a question")

    # Validate file ID
    try:
        file_id = str(UUID(file_id))

    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid file ID")

    # Find the actual uploaded file type
    extension = get_file_extension(file_id)

    # Create a unique cache key
    cache_key = create_cache_key(
        file_id,
        question
    )

    # Check Redis for an existing answer
    cached_answer = get_cached_answer(cache_key)

    if cached_answer is not None:

        print("Redis cache hit")

        return cached_answer

    print("Redis cache miss")

    # Give the agent only the correct tool
    if extension == ".pdf":

        available_tools = [document_analysis]
        file_type = "PDF document"

    else:

        available_tools = [sql_analysis]
        file_type = "structured dataset"

    # Create the LangGraph agent
    agent = create_react_agent(
        model=llm,
        tools=available_tools,
        prompt=f"""
You are an AI Business Analytics and Decision Support Agent.

The uploaded file is a {file_type}.

Your job is to answer the user's question using the available tool.

IMPORTANT RULES:

1. Use the available tool to answer the question.
2. Call the tool only once.
3. Do not invent information or figures.
4. Use the tool result to prepare your final answer.
5. If information is unavailable, clearly mention it.
6. Use simple and professional business language.
7. Organize the answer with headings, lists or tables when useful.
"""
    )

    try:

        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            f"Uploaded file ID: {file_id}\n"
                            f"User question: {question}"
                        )
                    }
                ]
            },
            config={
                "recursion_limit": 10
            }
        )

        answer = result["messages"][-1].content

        # Store the answer in Redis for future use
        cache_answer(
            cache_key,
            answer
        )

        return answer

    except Exception as error:

        print("Agent execution error:", error)

        raise
