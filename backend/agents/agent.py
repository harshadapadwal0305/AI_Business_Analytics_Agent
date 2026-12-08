
import os
from uuid import UUID

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.tools import tool
from langgraph.prebuilt import create_react_agent

from backend.agents.sql_tool import analyze_dataset
from backend.rag.response import generate_response


load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    raise ValueError("GROQ_API_KEY is missing from .env file")


# Initialize the LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)


# Tool 1: Analyze structured business datasets
@tool
def sql_analysis(question: str, file_id: str) -> str:
    """
    Use this tool to analyze CSV, Excel, JSON or TSV
    business datasets using SQL queries.

    Input: Business question and uploaded dataset file ID.
    Output: Business analysis and generated SQL query.
    """

    try:
        answer, sql_query = analyze_dataset(question, file_id)

        return (
            f"Analysis:\n{answer}\n\n"
            f"SQL Query:\n{sql_query}"
        )

    except Exception as error:
        return f"SQL analysis failed: {error}"


# Tool 2: Analyze PDF documents using RAG
@tool
def document_analysis(question: str, file_id: str) -> str:
    """
    Use this tool to search and answer questions
    from uploaded PDF documents using RAG.

    Input: Business question and uploaded PDF file ID.
    Output: Answer with source page numbers.
    """

    try:
        UUID(file_id)

        answer, sources = generate_response(question, file_id)

        return (
            f"Answer:\n{answer}\n\n"
            f"Source Pages:\n{sources}"
        )

    except Exception as error:
        return f"Document analysis failed: {error}"


# Add tools to the agent
tools = [
    sql_analysis,
    document_analysis
]


# Create the ReAct agent
agent = create_react_agent(
    model=llm,
    tools=tools,
    prompt="""
You are an AI Business Analytics and Decision Support Agent.

Your job is to help business managers analyze uploaded files
and answer their business questions.

Choose the correct tool based on the uploaded file:

1. Use sql_analysis for structured datasets such as CSV,
   Excel, JSON and TSV files.

2. Use document_analysis for PDF documents.

3. Use the tool output to prepare a clear and accurate answer.

4. Do not invent figures or information.

5. If a tool fails, explain the problem clearly.

6. Use simple business language and organize answers
   with headings, bullet points or tables when useful.

7. If the selected tool fails, report its error clearly.
   Do not switch to another tool just because the first tool failed.
"""
)


# Run the agent
def run_agent(question, file_id):

    if not question.strip():
        raise ValueError("Please enter a question")

    try:
        UUID(file_id)
    except ValueError:
        raise ValueError("Invalid file ID")

    result = agent.invoke({
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Uploaded file ID: {file_id}\n"
                    f"User question: {question}"
                )
            }
        ]
    })

    return result["messages"][-1].content
