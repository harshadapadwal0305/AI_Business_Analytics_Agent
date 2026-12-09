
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


# Initialize LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0,
    max_tokens=1500
)


# Identify general document questions
def is_general_question(question):

    question = question.lower()

    general_phrases = [
        "what is this document about",
        "what is this pdf about",
        "what does this document contain",
        "what does this pdf contain",
        "summarize this document",
        "summarize this pdf",
        "give me a summary",
        "provide an overview",
        "give me an overview",
        "what are the contents",
        "what topics are covered",
        "what are the main topics",
        "explain the document",
        "tell me about this document"
    ]

    return any(
        phrase in question
        for phrase in general_phrases
    )


# Generate answer using RAG
def generate_response(question, file_id):

    # Select retrieval method
    if is_general_question(question):

        selected_chunks = get_overview_chunks(file_id)

    else:

        selected_chunks = search_chunks(
            question,
            file_id
        )

    if not selected_chunks:

        return (
            "I could not find relevant information "
            "in the uploaded document.",
            []
        )

    # Prepare document context
    context_parts = []

    for chunk in selected_chunks:

        context_parts.append(
            f"PDF Page {chunk['page_number']}:\n"
            f"{chunk['text']}"
        )

    context = "\n\n".join(context_parts)

    # Prepare prompt
    prompt = f"""
You are a reliable AI Document Analysis Assistant.

Answer the user's question using the supplied document context.

IMPORTANT RULES:

1. Use the supplied document context as your primary source.

2. For document overview questions, identify the major
   sections, assignments, chapters or subjects covered.

3. Give priority to the actual main content of the document.
   Do not mistake administrative details for major topics.

4. Briefly explain each major topic using the available text.

5. Use the original PDF page numbers provided in the context.

6. Never guess page numbers or invent missing information.

7. If a topic is mentioned but its details are unavailable,
   clearly state that limitation.

8. Do not invent titles, dates, figures, names or facts.

9. Clearly distinguish document information from
   additional explanations based on general knowledge.

10. Do not claim to have read content that is not present
    in the supplied context.

11. If the context does not contain enough information,
    explain what is missing.

12. Use clear headings, bullet points and tables
    whenever useful.

DOCUMENT CONTEXT:

{context}

USER QUESTION:

{question}

Provide an accurate and well-organized answer.
"""

    try:

        result = llm.invoke(prompt)

        answer = result.content

    except Exception as error:

        print("RAG generation error:", error)

        error_message = str(error).lower()

        if (
            "rate_limit" in error_message
            or "tokens per minute" in error_message
        ):
            raise ValueError(
                "Groq rate limit reached. Please wait "
                "before asking another question."
            )

        raise ValueError(
            "Unable to generate an answer from the document."
        )

    # Collect source pages
    sources = sorted(set(
        chunk["page_number"]
        for chunk in selected_chunks
    ))

    return answer, sources
