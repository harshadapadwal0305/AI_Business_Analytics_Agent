
import chromadb


client = chromadb.PersistentClient(path="vector_db")

vector_db = client.get_or_create_collection(
    name="business_documents"
)


# Store document chunks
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


# Retrieve all chunks of a document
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


# Retrieve relevant chunks using semantic search
def search_chunks(question, file_id, max_chunks=6):

    existing_chunks = vector_db.get(
        where={"file_id": file_id},
        include=[]
    )

    total_chunks = len(existing_chunks["ids"])

    if total_chunks == 0:
        return []

    result = vector_db.query(
        query_texts=[question],
        n_results=min(max_chunks, total_chunks),
        where={"file_id": file_id},
        include=["documents", "metadatas", "distances"]
    )

    if not result["documents"] or not result["documents"][0]:
        return []

    selected_indexes = set()

    for metadata in result["metadatas"][0]:

        index = metadata["chunk_index"]

        selected_indexes.add(index)

        if index > 0:
            selected_indexes.add(index - 1)

        if index + 1 < total_chunks:
            selected_indexes.add(index + 1)

    all_chunks = get_document_chunks(file_id)

    selected_chunks = [
        chunk
        for chunk in all_chunks
        if chunk["chunk_index"] in selected_indexes
    ]

    return selected_chunks


# Retrieve representative content from across the document
def get_overview_chunks(file_id, max_pages=20):

    all_chunks = get_document_chunks(file_id)

    if not all_chunks:
        return []

    # Group chunks by their original PDF page
    page_chunks = {}

    for chunk in all_chunks:

        page_number = chunk["page_number"]

        if page_number not in page_chunks:
            page_chunks[page_number] = []

        page_chunks[page_number].append(chunk)

    page_numbers = sorted(page_chunks.keys())

    # Select pages distributed across the document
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

    # Take the first chunk from each selected page
    overview_chunks = []

    for page_number in selected_pages:

        page_chunks[page_number].sort(
            key=lambda item: item["chunk_index"]
        )

        overview_chunks.append(
            page_chunks[page_number][0]
        )

    return overview_chunks
