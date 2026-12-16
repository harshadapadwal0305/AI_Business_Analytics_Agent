
import os
import time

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


# --------------------------------------------------
# 1. Identify general document questions
# --------------------------------------------------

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
        "tell me about this document",
        "describe this document",
        "document summary",
        "pdf summary"
    ]

    return any(
        phrase in question
        for phrase in general_phrases
    )


# --------------------------------------------------
# 2. Generate answer using RAG
# --------------------------------------------------

def generate_response(question, file_id):

    total_start = time.perf_counter()

    try:

        if not question or not question.strip():
            raise ValueError("Please enter a question.")

        # Select retrieval method
        retrieval_start = time.perf_counter()

        if is_general_question(question):

            selected_chunks = get_overview_chunks(file_id)
            retrieval_type = "Document overview retrieval"

        else:

            selected_chunks = search_chunks(
                question,
                file_id
            )
            retrieval_type = "Relevant chunk retrieval"

        retrieval_time = time.perf_counter() - retrieval_start

        print(
            f"[TIMING] PDF {retrieval_type}: "
            f"{retrieval_time:.2f} seconds"
        )

        print(
            f"[RAG] Retrieved chunks: {len(selected_chunks) if selected_chunks else 0}"
        )

        if not selected_chunks:

            return (
                "I could not find relevant information "
                "in the uploaded document. Please try "
                "asking the question differently.",
                []
            )

        # Prepare document context
        context_start = time.perf_counter()

        context_parts = []

        for chunk in selected_chunks:

            context_parts.append(
                f"PDF Page {chunk['page_number']}:\n"
                f"{chunk['text']}"
            )

        context = "\n\n".join(context_parts)

        print(
            f"[TIMING] PDF context preparation: "
            f"{time.perf_counter() - context_start:.2f} seconds"
        )

        # Prepare prompt
        prompt = f"""
You are an AI Document Analysis Assistant.

Your task is to understand and explain uploaded PDF documents.

The document may contain:
- Business reports
- Company information
- Financial reports
- Research papers
- Educational material
- Assignments
- Manuals
- Policies
- General documents

USER QUESTION:
{question}

DOCUMENT CONTEXT:
{context}

IMPORTANT INSTRUCTIONS:

1. Answer using the supplied document context.

2. First understand what the user is asking.
   Do not assume every question is about an assignment,
   chapter or section.

3. For general document questions:
   - Explain what the document is about.
   - Identify its major topics and sections.
   - Explain the important information briefly.
   - Avoid focusing only on introductory or administrative details.

4. For specific questions:
   - Answer the exact question.
   - Include relevant details from the document.
   - Do not provide an unrelated document summary.

5. For business documents:
   - Explain relevant business information clearly.
   - Identify important figures, findings and observations.
   - Do not invent financial calculations.

6. For educational documents:
   - Explain concepts in simple language.
   - Identify relevant assignments or chapters only when asked.

7. Use original PDF page numbers provided in the context.

8. Never invent information, figures, dates, titles or page numbers.

9. If information is unavailable, clearly explain that
   the supplied document context does not contain it.

10. If the question asks for information beyond the document,
    distinguish general knowledge from document facts.

11. Use headings, bullet points and tables when useful.

12. Never expose internal file IDs or technical retrieval details.

Provide a clear, relevant and accurate answer.
"""

        # Generate answer using Groq
        llm_start = time.perf_counter()

        try:

            result = llm.invoke(prompt)

            answer = result.content.strip()

            if not answer:
                raise ValueError("The AI returned an empty answer.")

        except Exception as error:

            print("RAG generation error:", error)

            error_message = str(error).lower()

            if "413" in error_message or "request too large" in error_message:

                raise ValueError(
                    "The PDF context is too large for the AI service. "
                    "Please try a more specific question."
                ) from error

            if (
                "rate_limit" in error_message
                or "tokens per minute" in error_message
                or "429" in error_message
            ):
                raise ValueError(
                    "Groq rate limit reached. Please wait "
                    "before asking another question."
                ) from error

            raise ValueError(
                "Unable to generate an answer from the document."
            ) from error

        finally:

            print(
                f"[TIMING] Groq PDF answer generation: "
                f"{time.perf_counter() - llm_start:.2f} seconds"
            )

        # Collect source pages
        sources = sorted(set(
            chunk["page_number"]
            for chunk in selected_chunks
        ))

        return answer, sources

    finally:

        print(
            f"[TIMING] Total PDF RAG response: "
            f"{time.perf_counter() - total_start:.2f} seconds"
        )
