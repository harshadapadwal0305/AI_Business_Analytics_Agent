
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(pages):

    if not pages:
        raise ValueError("No readable text found in PDF")

    # Split text while trying to preserve paragraphs and sentences
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1200,
        chunk_overlap=200,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]
    )

    all_chunks = []

    for page in pages:

        page_number = page["page_number"]
        page_text = page["text"].strip()

        if not page_text:
            continue

        chunks = splitter.split_text(page_text)

        for chunk in chunks:

            if chunk.strip():

                all_chunks.append({
                    "text": chunk.strip(),
                    "page_number": page_number
                })

    if not all_chunks:
        raise ValueError("No text chunks could be created")

    return all_chunks
