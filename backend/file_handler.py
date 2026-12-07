
import os
import pandas as pd
import pymupdf


def read_pdf_pages(file_path):
    pages = []

    try:
        with pymupdf.open(file_path) as document:
            for page_number, page in enumerate(document, start=1):
                page_text = page.get_text().strip()

                if page_text:
                    pages.append({
                        "page_number": page_number,
                        "text": page_text
                    })

        return pages

    except Exception as error:
        raise ValueError(f"Unable to read PDF: {error}")


def read_dataset(file_path):
    extension = os.path.splitext(file_path)[1].lower()

    try:
        if extension == ".csv":
            data = pd.read_csv(file_path, low_memory=False)

        elif extension in [".xlsx", ".xls"]:
            data = pd.read_excel(file_path)

        elif extension == ".json":
            data = pd.read_json(file_path)

        elif extension == ".tsv":
            data = pd.read_csv(file_path, sep="\t", low_memory=False)

        else:
            raise ValueError("Unsupported file format")

        return data

    except Exception as error:
        raise ValueError(f"Unable to read dataset: {error}")
