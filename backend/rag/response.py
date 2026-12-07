
import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

from backend.rag.vector_store import (
    search_chunks,
    get_overview_chunks
)

load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    raise ValueError("GROQ_API_KEY is missing from .env file")


# Initialize the LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b"
)


# Identify general document questions
def is_general_question(question):

    question = question.lower()

    general_phrases = [
        "what is this pdf about",
        "what is this document about",
        "what does this pdf contain",
        "what does this document contain",
        "summarize this pdf",
        "summarize this document",
        "give me a summary",
        "provide an overview",
        "give me an overview",
        "what are the contents",
        "what topics are covered",
        "explain the document",
        "tell me about this document",
        "tell me what this contains"
    ]

    return any(
        phrase in question
        for phrase in general_phrases
    )


# Generate an answer using RAG
def generate_response(question, file_id):

    # Retrieve relevant document chunks
    if is_general_question(question):
        selected_chunks = get_overview_chunks(file_id)

    else:
        selected_chunks = search_chunks(
            question,
            file_id
        )

    # Check whether relevant information exists
    if not selected_chunks:
        return (
            "I could not find relevant information "
            "in the uploaded document.",
            []
        )

    # Prepare document context with page numbers
    context = ""

    for chunk in selected_chunks:

        context += (
            f"\nPage {chunk['page_number']}:\n"
            f"{chunk['text']}\n"
        )

    # LLM prompt
    prompt = f"""
You are an intelligent AI Business Analytics and
Document Analysis Assistant.

Your role is to help business managers understand,
analyze and extract useful insights from their
uploaded business documents and reports.

Carefully understand the user's question and provide
an accurate, relevant and meaningful answer based on
the available document context.

INSTRUCTIONS:

1. Understand the document context before answering.
   Identify its subject, purpose, important topics,
   sections and relevant information.

2. Answer according to the user's actual question.
   Avoid generic answers when specific information
   is requested.

3. For general document questions, provide a meaningful
   overview covering its purpose, major sections,
   important topics and key information.

4. For specific questions, explain the relevant
   information clearly and accurately.

5. If the user asks multiple questions, address
   every part separately.

6. When numerical or business information is available,
   present it clearly. Explain relevant figures, trends,
   comparisons and relationships when supported by
   the document.

7. Do not invent facts, figures or conclusions.
   Base your answers on the provided context.
   Clearly distinguish reasonable interpretations
   from information explicitly stated in the document.

8. If information is missing or insufficient,
   mention the limitation instead of guessing.

9. Use headings, bullet points or tables whenever
   they make the answer easier to understand.

10. Avoid unnecessary repetition and stay focused
    on the user's question.

11. Include relevant source page numbers whenever
    available.

12. Maintain a professional, clear and helpful tone.
    Use language that business managers can understand.

DOCUMENT CONTEXT:
{context}

USER QUESTION:
{question}

Provide a complete, accurate and well-organized answer.
"""

    # Generate the final answer
    result = llm.invoke(prompt)

    # Collect source page numbers
    sources = sorted(set(
        chunk["page_number"]
        for chunk in selected_chunks
    ))

    return result.content, sources
