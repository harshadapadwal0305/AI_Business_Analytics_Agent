
import os
import time

import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import types


# --------------------------------------------------
# ENVIRONMENT SETTINGS
# --------------------------------------------------

load_dotenv()

GEMINI_MODEL = "gemini-embedding-001"

EMBEDDING_DIMENSION = 768

BATCH_SIZE = 32

MAX_EMBEDDING_RETRIES = 5

MAX_CONTEXT_CHARS = 7000

MAX_CONTEXT_CHUNKS = 12


# --------------------------------------------------
# GEMINI EMBEDDING CLIENT
# --------------------------------------------------

def get_embedding_client():

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from .env file")

    return genai.Client(api_key=api_key)


# --------------------------------------------------
# CHECK WHETHER AN ERROR CAN BE RETRIED
# --------------------------------------------------

def is_temporary_error(error):

    error_message = str(error).lower()

    temporary_errors = [
        "429",
        "resource_exhausted",
        "rate limit",
        "quota",
        "503",
        "service unavailable",
        "500",
        "internal server error",
        "temporarily unavailable",
        "timeout"
    ]

    return any(
        message in error_message
        for message in temporary_errors
    )


# --------------------------------------------------
# GENERATE EMBEDDINGS WITH AUTOMATIC RETRIES
# --------------------------------------------------

def generate_embeddings(
    texts,
    task_type="RETRIEVAL_DOCUMENT"
):

    if not texts:
        return []

    client = get_embedding_client()

    all_embeddings = []

    # Process texts in batches
    for start in range(0, len(texts), BATCH_SIZE):

        batch = texts[start:start + BATCH_SIZE]

        embeddings = None

        # Retry temporary Gemini API failures
        for attempt in range(MAX_EMBEDDING_RETRIES):

            try:

                response = client.models.embed_content(
                    model=GEMINI_MODEL,
                    contents=batch,
                    config=types.EmbedContentConfig(
                        task_type=task_type,
                        output_dimensionality=EMBEDDING_DIMENSION
                    )
                )

                if not response.embeddings:
                    raise ValueError(
                        "Gemini returned empty embeddings"
                    )

                embeddings = [
                    item.values
                    for item in response.embeddings
                ]

                if len(embeddings) != len(batch):
                    raise ValueError(
                        "Embedding count does not match input text count"
                    )

                break

            except Exception as error:

                if not is_temporary_error(error):
                    raise

                if attempt == MAX_EMBEDDING_RETRIES - 1:
                    raise RuntimeError(
                        "Gemini embedding failed after multiple retries"
                    ) from error

                wait_time = 5 * (2 ** attempt)

                print(
                    f"Gemini temporary error. "
                    f"Retrying in {wait_time} seconds. "
                    f"Attempt {attempt + 1}/{MAX_EMBEDDING_RETRIES}"
                )

                time.sleep(wait_time)

        if embeddings is None:
            raise RuntimeError(
                "Unable to generate embeddings"
            )

        all_embeddings.extend(embeddings)

    return all_embeddings


# --------------------------------------------------
# CHROMADB INITIALIZATION
# --------------------------------------------------

BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))
    )
)

VECTOR_DB_PATH = os.path.join(
    BASE_DIR,
    "vector_db"
)

client = chromadb.PersistentClient(
    path=VECTOR_DB_PATH
)

collection = client.get_or_create_collection(
    name="business_documents_gemini",
    metadata={
        "hnsw:space": "cosine"
    }
)


# --------------------------------------------------
# LIMIT RETRIEVED CONTEXT
# --------------------------------------------------

def limit_context_chunks(chunks):

    selected_chunks = []

    total_characters = 0

    for chunk in chunks:

        if len(selected_chunks) >= MAX_CONTEXT_CHUNKS:
            break

        text = chunk.get("text", "")

        page_number = chunk.get("page_number", "Unknown")

        remaining_characters = (
            MAX_CONTEXT_CHARS - total_characters
        )

        if remaining_characters <= 0:
            break

        text = text[:remaining_characters]

        selected_chunks.append({
            "text": text,
            "page_number": page_number
        })

        total_characters += len(text)

    return selected_chunks


# --------------------------------------------------
# STORE PDF CHUNKS IN CHROMADB
# --------------------------------------------------

def store_chunks(chunks, file_id):

    if not chunks:
        raise ValueError("No document chunks available")

    documents = [
        chunk["text"]
        for chunk in chunks
    ]

    ids = [
        f"{file_id}_{index}"
        for index in range(len(chunks))
    ]

    metadatas = [
        {
            "file_id": str(file_id),
            "chunk_index": index,
            "page_number": int(chunk["page_number"])
        }
        for index, chunk in enumerate(chunks)
    ]

    print(
        f"Generating embeddings for {len(documents)} chunks..."
    )

    embeddings = generate_embeddings(
        documents,
        task_type="RETRIEVAL_DOCUMENT"
    )

    # Delete old chunks only after new embeddings are generated
    collection.delete(
        where={
            "file_id": str(file_id)
        }
    )

    # Store new document chunks
    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings
    )

    print(
        f"Successfully stored {len(documents)} chunks."
    )

    return len(documents)


# --------------------------------------------------
# GET ALL CHUNKS FOR A DOCUMENT
# --------------------------------------------------

def get_document_chunks(file_id):

    result = collection.get(
        where={
            "file_id": str(file_id)
        },
        include=[
            "documents",
            "metadatas"
        ]
    )

    documents = result.get("documents") or []

    metadatas = result.get("metadatas") or []

    chunks = []

    for document, metadata in zip(documents, metadatas):

        chunks.append({
            "text": document,
            "page_number": metadata.get(
                "page_number",
                "Unknown"
            ),
            "chunk_index": metadata.get(
                "chunk_index",
                0
            )
        })

    chunks.sort(
        key=lambda item: item["chunk_index"]
    )

    return chunks


# --------------------------------------------------
# SEMANTIC SEARCH WITH NEIGHBORING CHUNKS
# --------------------------------------------------

def search_chunks(question, file_id, top_k=5):

    # Check whether document chunks exist
    total_chunks = collection.count(
        where={
            "file_id": str(file_id)
        }
    )

    if total_chunks == 0:
        return []

    # Generate embedding for the question
    query_embedding = generate_embeddings(
        [question],
        task_type="RETRIEVAL_QUERY"
    )[0]

    # Search relevant chunks
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, total_chunks),
        where={
            "file_id": str(file_id)
        },
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    matched_documents = (
        results.get("documents") or [[]]
    )[0]

    matched_metadatas = (
        results.get("metadatas") or [[]]
    )[0]

    if not matched_documents:
        return []

    # Retrieve all chunks to include neighboring context
    all_chunks = get_document_chunks(file_id)

    chunks_by_index = {
        chunk["chunk_index"]: chunk
        for chunk in all_chunks
    }

    selected_indices = set()

    # Include the matched chunks and their neighbors
    for metadata in matched_metadatas:

        chunk_index = metadata.get(
            "chunk_index",
            0
        )

        selected_indices.add(chunk_index)

        if chunk_index > 0:
            selected_indices.add(chunk_index - 1)

        if chunk_index + 1 < len(all_chunks):
            selected_indices.add(chunk_index + 1)

    selected_chunks = [
        chunks_by_index[index]
        for index in sorted(selected_indices)
        if index in chunks_by_index
    ]

    # Apply context limits
    return limit_context_chunks(
        selected_chunks
    )


# --------------------------------------------------
# GET DOCUMENT OVERVIEW CHUNKS
# --------------------------------------------------

def get_overview_chunks(file_id):

    all_chunks = get_document_chunks(file_id)

    if not all_chunks:
        return []

    # Select representative chunks from different pages
    selected_chunks = []

    seen_pages = set()

    for chunk in all_chunks:

        page_number = chunk["page_number"]

        if page_number not in seen_pages:

            selected_chunks.append(chunk)

            seen_pages.add(page_number)

        if len(selected_chunks) >= MAX_CONTEXT_CHUNKS:
            break

    return limit_context_chunks(
        selected_chunks
    )


# --------------------------------------------------
# DELETE DOCUMENT CHUNKS
# --------------------------------------------------

def delete_document_chunks(file_id):

    collection.delete(
        where={
            "file_id": str(file_id)
        }
    )

    print(
        f"Deleted document chunks for file: {file_id}"
    )

    return True
