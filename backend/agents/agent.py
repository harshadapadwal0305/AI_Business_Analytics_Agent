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

    upload_folder = "uploads"

    for extension in supported_extensions:

        file_path = os.path.join(
            upload_folder,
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

    # Validate the uploaded file ID
    try:
        file_id = str(UUID(str(file_id).strip()))

    except (ValueError, TypeError, AttributeError):
        print("Received invalid file ID:", repr(file_id))
        raise ValueError(
            "Invalid file ID received from the frontend. "
            "Please upload the file again."
        )

    # Identify the uploaded file type
    extension = get_file_extension(file_id)

    # Create a unique cache key
    cache_key = create_cache_key(
        file_id,
        question
    )

    # Check Redis cache
    cached_answer = get_cached_answer(cache_key)

    if cached_answer is not None:
        print("Redis cache hit")
        return cached_answer

    print("Redis cache miss")

    # Tool 1: Structured dataset analysis
    @tool
    def sql_analysis(question: str) -> str:
        """
        Analyze structured business datasets such as CSV,
        Excel, JSON and TSV files.

        Use this tool for calculations, sales analysis,
        comparisons, trends and business insights.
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
    def document_analysis(question: str) -> str:
        """
        Answer questions about uploaded PDF documents,
        reports, policies and other textual information.
        """

        answer, sources = generate_response(
            question,
            file_id
        )

        return (
            f"Answer:\n{answer}\n\n"
            f"Source PDF Pages:\n{sources}"
        )

    # Make both tools available to the agent
    available_tools = [
        sql_analysis,
        document_analysis
    ]

    # Create the LangGraph agent
    agent = create_react_agent(
        model=llm,
        tools=available_tools,
        prompt=f"""
You are an AI Business Analytics and Decision Support Agent.

The user has uploaded one file.

File type: {extension}

Your responsibility is to understand the user's question
and select the correct analysis tool.

TOOL SELECTION RULES:

1. Use sql_analysis for structured datasets:
   CSV, Excel, JSON and TSV.

2. Use document_analysis for PDF documents.

3. Do not use SQL analysis for PDF documents.

4. Do not use document retrieval for structured datasets.

5. Select the tool according to the uploaded file type
   and the user's question.

6. Call only the appropriate tool.

ANSWERING RULES:

1. Always use the selected tool to answer the question.
2. Never invent information, figures or results.
3. Use the tool result to prepare the final answer.
4. If information is unavailable, clearly mention it.
5. Use simple and professional business language.
6. Organize the answer with headings, lists or tables
   when useful.
7. Do not expose internal file IDs.
"""
    )

    try:

        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            f"Uploaded file type: {extension}\n"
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

        if not answer:
            raise ValueError(
                "The AI agent returned an empty response."
            )

        # Cache the answer
        cache_answer(
            cache_key,
            answer
        )

        return answer

    except Exception as error:

        print("Agent execution error:", error)
        raise