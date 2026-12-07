
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(pages):

    if not pages:
        raise ValueError("No readable text found in PDF")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    all_chunks = []

    for page in pages:

        page_number = page["page_number"]
        page_text = page["text"]

        chunks = splitter.split_text(page_text)

        for chunk in chunks:
            all_chunks.append({
                "text": chunk,
                "page_number": page_number
            })

    if not all_chunks:
        raise ValueError("No text chunks could be created")

    return all_chunks
