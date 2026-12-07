
import chromadb

client = chromadb.PersistentClient(path="vector_db")

vector_db = client.get_or_create_collection(
    name="business_documents"
)


def store_chunks(chunks, file_id):

    ids = []
    metadatas = []
    documents = []

    for index, chunk in enumerate(chunks):

        ids.append(file_id + "_" + str(index))

        documents.append(chunk["text"])

        metadatas.append({
            "file_id": file_id,
            "page_number": chunk["page_number"],
            "chunk_index": index
        })

    vector_db.add(
        documents=documents,
        ids=ids,
        metadatas=metadatas
    )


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

    chunks.sort(key=lambda item: item["chunk_index"])

    return chunks


def search_chunks(question, file_id):

    result = vector_db.query(
        query_texts=[question],
        n_results=6,
        where={"file_id": file_id},
        include=["documents", "metadatas"]
    )

    documents = result["documents"][0]
    metadatas = result["metadatas"][0]

    chunks = []

    for document, metadata in zip(documents, metadatas):
        chunks.append({
            "text": document,
            "page_number": metadata["page_number"]
        })

    return chunks


def get_overview_chunks(file_id, max_chunks=24):

    all_chunks = get_document_chunks(file_id)

    if not all_chunks:
        return []

    # Select chunks spread across the entire document.
    total_chunks = len(all_chunks)

    if total_chunks <= max_chunks:
        return all_chunks

    selected_indexes = [
        round(i * (total_chunks - 1) / (max_chunks - 1))
        for i in range(max_chunks)
    ]

    return [all_chunks[index] for index in selected_indexes]
