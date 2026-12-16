
import chromadb


client = chromadb.PersistentClient(path="vector_db")

vector_db = client.get_or_create_collection(
    name="business_documents"
)


# Maximum context sent to Groq
MAX_CONTEXT_CHARS = 7000
MAX_CONTEXT_CHUNKS = 12


# --------------------------------------------------
# 1. Limit retrieved context safely
# --------------------------------------------------

def limit_context_chunks(chunks):

    selected_chunks = []
    total_chars = 0

    for chunk in chunks:

        page_number = chunk["page_number"]
        original_text = chunk["text"]

        page_prefix = f"PDF Page {page_number}:\n"
        remaining_chars = MAX_CONTEXT_CHARS - total_chars

        if remaining_chars <= len(page_prefix):
            break

        available_chars = remaining_chars - len(page_prefix)

        text = original_text[:available_chars]

        if not text.strip():
            continue

        selected_chunks.append({
            "text": text,
            "page_number": page_number,
            "chunk_index": chunk["chunk_index"]
        })

        total_chars += len(page_prefix) + len(text)

        if len(text) < len(original_text):
            break

        if len(selected_chunks) >= MAX_CONTEXT_CHUNKS:
            break

    print(
        f"[RAG] Context chunks selected: {len(selected_chunks)}"
    )

    print(
        f"[RAG] Context characters sent: {total_chars}"
    )

    return selected_chunks


# --------------------------------------------------
# 2. Store document chunks
# --------------------------------------------------

def store_chunks(chunks, file_id):

    if not chunks:
        raise ValueError("No document chunks to store")

    ids = []
    documents = []
    metadatas = []

    for index, chunk in enumerate(chunks):

        ids.append(f"{file_id}_{index}")
        documents.append(chunk["text"])

        metadatas.append({
            "file_id": file_id,
            "page_number": chunk["page_number"],
            "chunk_index": index
        })

    existing = vector_db.get(
        where={"file_id": file_id},
        include=[]
    )

    if existing["ids"]:
        vector_db.delete(ids=existing["ids"])

    vector_db.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas
    )

    print(
        f"[RAG] Stored {len(chunks)} chunks for uploaded PDF"
    )


# --------------------------------------------------
# 3. Retrieve all chunks of a document
# --------------------------------------------------

def get_document_chunks(file_id):

    result = vector_db.get(
        where={"file_id": file_id},
        include=["documents", "metadatas"]
    )

    chunks = []

    for document, metadata in zip(
        result["documents"],
        result["metadatas"]
    ):

        chunks.append({
            "text": document,
            "page_number": metadata["page_number"],
            "chunk_index": metadata["chunk_index"]
        })

    chunks.sort(
        key=lambda item: item["chunk_index"]
    )

    return chunks


# --------------------------------------------------
# 4. Retrieve relevant chunks using semantic search
# --------------------------------------------------

def search_chunks(question, file_id, max_chunks=8):

    all_chunks = get_document_chunks(file_id)

    if not all_chunks:
        return []

    result = vector_db.query(
        query_texts=[question],
        n_results=min(max_chunks, len(all_chunks)),
        where={"file_id": file_id},
        include=["documents", "metadatas", "distances"]
    )

    if not result["documents"] or not result["documents"][0]:
        return []

    chunk_lookup = {
        chunk["chunk_index"]: chunk
        for chunk in all_chunks
    }

    selected_indexes = []
    seen_indexes = set()

    def add_chunk(index):

        if (
            index in chunk_lookup
            and index not in seen_indexes
            and len(selected_indexes) < MAX_CONTEXT_CHUNKS
        ):

            selected_indexes.append(index)
            seen_indexes.add(index)

    # Prioritize directly matching chunks
    matched_indexes = [
        metadata["chunk_index"]
        for metadata in result["metadatas"][0]
    ]

    for index in matched_indexes:
        add_chunk(index)

    # Add neighboring chunks only if space remains
    for index in matched_indexes:

        add_chunk(index - 1)
        add_chunk(index + 1)

    selected_chunks = [
        chunk_lookup[index]
        for index in selected_indexes
    ]

    # Preserve original document order
    selected_chunks.sort(
        key=lambda item: item["chunk_index"]
    )

    return limit_context_chunks(selected_chunks)


# --------------------------------------------------
# 5. Retrieve representative content from across document
# --------------------------------------------------

def get_overview_chunks(file_id, max_pages=12):

    all_chunks = get_document_chunks(file_id)

    if not all_chunks:
        return []

    page_chunks = {}

    for chunk in all_chunks:

        page_number = chunk["page_number"]

        if page_number not in page_chunks:
            page_chunks[page_number] = []

        page_chunks[page_number].append(chunk)

    page_numbers = sorted(page_chunks.keys())

    if len(page_numbers) > max_pages:

        selected_pages = []

        for index in range(max_pages):

            position = round(
                index * (len(page_numbers) - 1) /
                (max_pages - 1)
            )

            selected_pages.append(page_numbers[position])

    else:

        selected_pages = page_numbers

    overview_chunks = []

    for page_number in selected_pages:

        page_chunks[page_number].sort(
            key=lambda item: item["chunk_index"]
        )

        # Select a representative chunk from each page
        representative_chunk = page_chunks[page_number][0]

        overview_chunks.append(representative_chunk)

    return limit_context_chunks(overview_chunks)


# --------------------------------------------------
# 6. Delete all chunks of a document
# --------------------------------------------------

def delete_document_chunks(file_id):

    vector_db.delete(
        where={"file_id": file_id}
    )

    print("[RAG] Deleted document chunks:", file_id)
