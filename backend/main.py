
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

from sqlalchemy import (
    inspect, MetaData, Table, select, func, case,
    Integer, Float, Numeric, String, Text,
    Date, DateTime, cast
)

from backend.file_handler import read_dataset, read_pdf_pages
from backend.database import engine
from backend.rag.document_processor import split_documents
from backend.rag.vector_store import store_chunks
from backend.agents.agent import run_agent
from backend.eda import generate_eda_report

import os
import uuid
import math


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="AI Business Analytics & Decision Support Agent",
    description="AI-powered business document and dataset analysis",
    version="1.0.0"
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class QuestionRequest(BaseModel):
    question: str
    file_id: str


# --------------------------------------------------
# PROJECT FOLDERS
# --------------------------------------------------

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
FRONTEND_FOLDER = os.path.join(BASE_DIR, "frontend")

MAX_FILE_SIZE = 500 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Track upload processing status
upload_jobs = {}


# --------------------------------------------------
# FRONTEND STATIC FILES
# --------------------------------------------------

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_FOLDER),
    name="static"
)


# --------------------------------------------------
# HOME PAGE
# --------------------------------------------------

@app.get("/")
def home():

    return FileResponse(
        os.path.join(FRONTEND_FOLDER, "index.html")
    )


# --------------------------------------------------
# BACKGROUND DATASET PROCESSING
# --------------------------------------------------

def process_dataset_in_background(file_id, file_path, file_size_mb):

    try:

        # Read the uploaded dataset
        data = read_dataset(file_path)

        if data.empty or len(data.columns) == 0:
            raise ValueError("Dataset contains no records")

        # Generate unique PostgreSQL table name
        table_name = "dataset_" + file_id.replace("-", "")

        # Insert dataset into PostgreSQL
        data.to_sql(
            name=table_name,
            con=engine,
            if_exists="fail",
            index=False,
            chunksize=500
        )

        # Save successful processing result
        upload_jobs[file_id] = {
            "status": "completed",
            "result": {
                "Message": "Dataset uploaded successfully",
                "File ID": file_id,
                "File Size (MB)": file_size_mb,
                "Rows": len(data),
                "Columns": list(data.columns),
                "Missing Values": data.isnull().sum().to_dict()
            }
        }

    
    except Exception as error:

        print("Background dataset processing error:", error)

        if str(error) == "Dataset contains no records":
            message = (
                "The uploaded file is empty or contains no records. "
                "Please upload a file containing data."
            )
        else:
            message = (
                "Unable to process the uploaded dataset. "
                "Please check your file and try again."
            )

        upload_jobs[file_id] = {
            "status": "failed",
            "message": message
        }



# --------------------------------------------------
# BACKGROUND PDF PROCESSING
# --------------------------------------------------

def process_pdf_in_background(file_id, file_path, file_size_mb):

    try:

        # Extract text from PDF pages
        pages = read_pdf_pages(file_path)

        if not pages:
            raise ValueError("No readable text found in PDF")

        # Split document into chunks
        chunks = split_documents(pages)

        if not chunks:
            raise ValueError("Unable to create document chunks")

        # Generate and store document embeddings
        store_chunks(chunks, file_id)

        # Save successful processing result
        upload_jobs[file_id] = {
            "status": "completed",
            "result": {
                "Message": "PDF uploaded successfully",
                "File ID": file_id,
                "File Size (MB)": file_size_mb,
                "Chunks Stored": len(chunks)
            }
        }

    except Exception as error:

        print("Background PDF processing error:", error)

        upload_jobs[file_id] = {
            "status": "failed",
            "message": "Unable to process the uploaded PDF."
        }


# --------------------------------------------------
# FILE UPLOAD API
# --------------------------------------------------

@app.post("/upload_dataset")
def upload_dataset(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):

    allowed_extensions = [
        ".csv", ".xlsx", ".xls",
        ".json", ".tsv", ".pdf"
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

    file_id = str(uuid.uuid4())

    file_name = file_id + extension
    file_path = os.path.join(UPLOAD_FOLDER, file_name)

    try:

        # Save uploaded file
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

        if file_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty"
            )

        file_size_mb = round(
            file_size / (1024 * 1024), 2
        )

        # ------------------------------------------
        # PDF BACKGROUND PROCESSING
        # ------------------------------------------

        if extension == ".pdf":

            upload_jobs[file_id] = {
                "status": "processing"
            }

            background_tasks.add_task(
                process_pdf_in_background,
                file_id,
                file_path,
                file_size_mb
            )

            return {
                "Message": "PDF received. Document processing started.",
                "File ID": file_id,
                "File Size (MB)": file_size_mb,
                "status": "processing"
            }

        # ------------------------------------------
        # STRUCTURED DATASET BACKGROUND PROCESSING
        # ------------------------------------------

        upload_jobs[file_id] = {
            "status": "processing"
        }

        background_tasks.add_task(
            process_dataset_in_background,
            file_id,
            file_path,
            file_size_mb
        )

        return {
            "Message": "File received. Dataset processing started.",
            "File ID": file_id,
            "File Size (MB)": file_size_mb,
            "status": "processing"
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

        print("Upload error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to upload the file"
        )

    finally:
        file.file.close()


# --------------------------------------------------
# UPLOAD STATUS API
# --------------------------------------------------

@app.get("/upload_status/{file_id}")
def get_upload_status(file_id: str):

    try:
        uuid.UUID(file_id)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid file ID"
        )

    job = upload_jobs.get(file_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Upload job not found"
        )

    return job


# --------------------------------------------------
# DATASET PREVIEW API
# --------------------------------------------------

@app.get("/dataset_preview/{file_id}")
def dataset_preview(file_id: str):

    # Validate file ID
    try:
        valid_id = uuid.UUID(file_id)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid file ID"
        )

    table_name = "dataset_" + valid_id.hex

    try:

        # Check whether the uploaded dataset exists
        if not inspect(engine).has_table(table_name):
            raise HTTPException(
                status_code=404,
                detail="Dataset not found"
            )

        # Read PostgreSQL table structure
        metadata = MetaData()

        table = Table(
            table_name,
            metadata,
            autoload_with=engine
        )

        with engine.connect() as connection:

            # Get the first 10 records
            result = connection.execute(
                select(table).limit(10)
            )

            preview_rows = [
                dict(row)
                for row in result.mappings().all()
            ]

        return {
            "columns": list(table.columns.keys()),
            "preview_rows": jsonable_encoder(preview_rows),
            "preview_count": len(preview_rows)
        }

    except HTTPException:
        raise

    except Exception as error:

        print("Dataset preview error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to display dataset preview"
        )


# --------------------------------------------------
# ANALYTICS API
# --------------------------------------------------

@app.get("/analytics/{file_id}")
def get_analytics(file_id: str):

    # Validate file ID
    try:
        valid_id = uuid.UUID(file_id)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid file ID"
        )

    table_name = "dataset_" + valid_id.hex

    try:

        # Check whether the uploaded dataset exists
        if not inspect(engine).has_table(table_name):
            raise HTTPException(
                status_code=404,
                detail="Dataset not found. Please upload a structured dataset."
            )

        # Read PostgreSQL table structure
        metadata = MetaData()

        table = Table(
            table_name,
            metadata,
            autoload_with=engine
        )

        # Identify numeric columns
        numeric_columns = [
            col for col in table.columns
            if isinstance(col.type, (Integer, Float, Numeric))
        ]

        # Identify text/category columns
        category_columns = [
            col for col in table.columns
            if isinstance(col.type, (String, Text))
        ]

        # Identify date columns
        date_columns = [
            col for col in table.columns
            if isinstance(col.type, (Date, DateTime))
        ]

        # Ignore ID columns and year columns as metrics
        def is_id_column(column):
            name = column.name.lower().replace("_", "")
            return name == "id" or name.endswith("id")

        def is_year_column(column):
            name = column.name.lower().replace("_", "")
            return name in ["year", "fiscalyear", "calendaryear"]

        valid_numeric = [
            col for col in numeric_columns
            if not is_id_column(col) and not is_year_column(col)
        ]

        # Select a useful business metric
        priority = [
            "totalpaybenefits",
            "totalpay",
            "revenue",
            "sales",
            "salary",
            "profit",
            "income",
            "expense",
            "cost",
            "amount",
            "quantity",
            "age"
        ]

        metric = None

        for keyword in priority:

            for col in valid_numeric:

                if keyword in col.name.lower().replace("_", ""):
                    metric = col
                    break

            if metric is not None:
                break

        # If no preferred metric is found, use a numeric column
        if metric is None and valid_numeric:
            metric = valid_numeric[0]

        charts = []
        eda_report = {}

        with engine.connect() as connection:

            # TOTAL RECORDS
            total_rows = connection.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            # MISSING VALUES
            missing_query = select(
                *[
                    func.sum(
                        case(
                            (col.is_(None), 1),
                            else_=0
                        )
                    ).label(col.name)
                    for col in table.columns
                ]
            )

            missing_result = connection.execute(
                missing_query
            ).mappings().one()

            missing_by_column = {
                col.name: int(missing_result[col.name] or 0)
                for col in table.columns
            }

            total_missing = sum(missing_by_column.values())

            # NUMERIC COLUMN AVERAGES
            numeric_averages = {}

            if valid_numeric:

                average_query = select(
                    *[
                        func.avg(col).label(col.name)
                        for col in valid_numeric
                    ]
                )

                average_result = connection.execute(
                    average_query
                ).mappings().one()

                for col in valid_numeric:

                    value = average_result[col.name]

                    if value is not None:

                        value = float(value)

                        if math.isfinite(value):
                            numeric_averages[col.name] = round(
                                value, 2
                            )

            # CATEGORY-BASED BUSINESS CHART
            suitable_categories = []

            ignored_words = [
                "name", "email", "address",
                "phone", "description", "comment"
            ]

            for col in category_columns:

                name = col.name.lower()

                if is_id_column(col):
                    continue

                if any(word in name for word in ignored_words):
                    continue

                category_count = connection.execute(
                    select(
                        func.count(func.distinct(col))
                    ).select_from(table)
                ).scalar_one()

                if 2 <= category_count <= 10:
                    suitable_categories.append(col)

            # Prefer business-related categories
            category_priority = [
                "department", "division", "region",
                "country", "city", "product",
                "category", "team", "status"
            ]

            suitable_categories.sort(
                key=lambda col: next(
                    (
                        index for index, word in enumerate(category_priority)
                        if word in col.name.lower()
                    ),
                    len(category_priority)
                )
            )

            if suitable_categories:

                category = suitable_categories[0]

                if metric is not None:

                    # Average is suitable for age, rates and scores
                    metric_name = metric.name.lower()

                    if any(word in metric_name for word in [
                        "age", "rate", "score", "rating", "price"
                    ]):
                        calculation = func.avg(metric)
                        calculation_name = "Average"
                    else:
                        calculation = func.sum(metric)
                        calculation_name = "Total"

                    chart_title = (
                        f"{calculation_name} {metric.name} "
                        f"by {category.name}"
                    )

                else:

                    calculation = func.count()
                    chart_title = f"Number of Records by {category.name}"

                result = connection.execute(
                    select(
                        category,
                        calculation.label("value")
                    )
                    .where(category.is_not(None))
                    .group_by(category)
                    .order_by(calculation.desc())
                    .limit(10)
                ).all()

                labels = []
                values = []

                for row in result:

                    value = float(row[1] or 0)

                    if math.isfinite(value):
                        labels.append(str(row[0])[:35])
                        values.append(round(value, 2))

                if labels:

                    charts.append({
                        "type": "horizontalBar",
                        "title": chart_title,
                        "description": (
                            f"Compares {metric.name if metric is not None else 'record count'} "
                            f"across different {category.name} groups."
                        ),
                        "labels": labels,
                        "values": values
                    })

            # YEARLY OR DATE-BASED TREND
            if metric is not None:

                year_column = None

                for col in numeric_columns:

                    if is_year_column(col):
                        year_column = col
                        break

                if date_columns:

                    date_column = date_columns[0]

                    period = func.date_trunc(
                        "month",
                        cast(date_column, DateTime)
                    )

                    result = connection.execute(
                        select(
                            period,
                            func.sum(metric)
                        )
                        .where(date_column.is_not(None))
                        .group_by(period)
                        .order_by(period)
                        .limit(100)
                    ).all()

                    labels = []
                    values = []

                    for row in result:

                        if row[0] is not None:

                            value = float(row[1] or 0)

                            if math.isfinite(value):
                                labels.append(row[0].strftime("%Y-%m"))
                                values.append(round(value, 2))

                    if len(labels) >= 2:

                        charts.append({
                            "type": "line",
                            "title": f"{metric.name} Trend Over Time",
                            "description": (
                                f"Shows how {metric.name} changes over time."
                            ),
                            "labels": labels,
                            "values": values
                        })

                elif year_column is not None:

                    result = connection.execute(
                        select(
                            year_column,
                            func.sum(metric)
                        )
                        .where(year_column.is_not(None))
                        .group_by(year_column)
                        .order_by(year_column)
                    ).all()

                    labels = []
                    values = []

                    for row in result:

                        value = float(row[1] or 0)

                        if math.isfinite(value):
                            labels.append(str(row[0]))
                            values.append(round(value, 2))

                    if len(labels) >= 2:

                        charts.append({
                            "type": "line",
                            "title": f"{metric.name} by Year",
                            "description": (
                                f"Shows the yearly trend in {metric.name}."
                            ),
                            "labels": labels,
                            "values": values
                        })

            # Generate Exploratory Data Analysis report
            # This also runs when there are no numeric columns.
            eda_report = generate_eda_report(
                connection,
                table,
                valid_numeric,
                category_columns,
                missing_by_column,
                total_rows
            )

        # ANALYTICS RESPONSE
        non_empty_missing = {
            name: count
            for name, count in missing_by_column.items()
            if count > 0
        }

        average_chart = {
            "labels": list(numeric_averages.keys())[:8],
            "values": list(numeric_averages.values())[:8]
        }

        missing_chart = {
            "labels": list(non_empty_missing.keys())[:8],
            "values": list(non_empty_missing.values())[:8]
        }

        return {
            "total_rows": total_rows,
            "total_columns": len(table.columns),
            "total_missing_values": total_missing,
            "numeric_columns": len(valid_numeric),
            "numeric_averages": numeric_averages,
            "average_chart": average_chart,
            "missing_chart": missing_chart,
            "charts": charts,
            "eda": eda_report
        }

    except HTTPException:
        raise

    except Exception as error:

        print("Analytics processing error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to generate dataset analytics"
        )


# --------------------------------------------------
# QUESTION-ANSWERING API
# --------------------------------------------------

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
