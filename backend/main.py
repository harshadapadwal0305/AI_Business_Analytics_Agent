
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel

from backend.file_handler import read_dataset, read_pdf_pages
from backend.database import engine
from backend.rag.document_processor import split_documents
from backend.rag.vector_store import store_chunks
from backend.agents.agent import run_agent

import os
import uuid


app = FastAPI(
    title="AI Business Analytics & Decision Support Agent",
    description="AI-powered business document and dataset analysis",
    version="1.0.0"
)


UPLOAD_FOLDER = "uploads"
MAX_FILE_SIZE = 500 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# Home API
@app.get("/")
def home():
    return {
        "Message": "AI Business Analytics Agent is running successfully"
    }


# Upload API
@app.post("/upload_dataset")
def upload_dataset(file: UploadFile = File(...)):

    allowed_extensions = [
        ".csv", ".xlsx", ".xls", ".json", ".tsv", ".pdf"
    ]

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Please select a file"
        )

    extension = os.path.splitext(file.filename)[1].lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format"
        )

    # Generate a unique ID for every uploaded file
    file_id = str(uuid.uuid4())

    file_name = file_id + extension
    file_path = os.path.join(UPLOAD_FOLDER, file_name)

    try:

        # Save uploaded file in small chunks
        file_size = 0

        with open(file_path, "wb") as buffer:

            while True:

                chunk = file.file.read(CHUNK_SIZE)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File size exceeds the 500 MB limit"
                    )

                buffer.write(chunk)

        # Check for empty files
        if file_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty"
            )

        # Process PDF using RAG
        if extension == ".pdf":

            pages = read_pdf_pages(file_path)

            if not pages:
                raise HTTPException(
                    status_code=400,
                    detail="No readable text found in PDF"
                )

            # Split PDF pages into chunks
            chunks = split_documents(pages)

            # Store chunks in ChromaDB
            store_chunks(chunks, file_id)

            return {
                "Message": "PDF uploaded successfully",
                "File ID": file_id,
                "File Size (MB)": round(
                    file_size / (1024 * 1024), 2
                ),
                "Chunks Stored": len(chunks)
            }

        # Process structured datasets
        data = read_dataset(file_path)

        if data.empty:
            raise HTTPException(
                status_code=400,
                detail="Dataset contains no records"
            )

        # Generate a unique PostgreSQL table name
        table_name = "dataset_" + file_id.replace("-", "")

        # Store dataset in PostgreSQL
        data.to_sql(
            name=table_name,
            con=engine,
            if_exists="fail",
            index=False,
            chunksize=500
        )

        return {
            "Message": "Dataset uploaded successfully",
            "File ID": file_id,
            "File Size (MB)": round(
                file_size / (1024 * 1024), 2
            ),
            "Rows": len(data),
            "Columns": list(data.columns),
            "Missing Values": data.isnull().sum().to_dict()
        }

    except HTTPException:

        if os.path.exists(file_path):
            os.remove(file_path)

        raise

    except ValueError as error:

        if os.path.exists(file_path):
            os.remove(file_path)

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        if os.path.exists(file_path):
            os.remove(file_path)

        print("Upload processing error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to process the uploaded file"
        )

    finally:
        file.file.close()



# Question request format
class QuestionRequest(BaseModel):

    question: str
    file_id: str


# Question-answering API
@app.post("/ask_question")
def ask_question(request: QuestionRequest):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a question"
        )

    if not request.file_id.strip():
        raise HTTPException(
            status_code=400,
            detail="File ID is required"
        )

    try:

        answer = run_agent(
            request.question,
            request.file_id
        )

        return {
            "Question": request.question,
            "Answer": answer
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        print("Question processing error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer"
        )
