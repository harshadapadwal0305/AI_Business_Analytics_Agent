# BizAnalytics AI

### AI Business Analytics & Decision Support Agent

## Project Overview

BizAnalytics AI is an AI-powered business analytics and decision-support platform designed to help managers analyse business datasets and documents using natural language.

The platform enables managers to upload business datasets or PDF documents, ask questions about their information, and receive AI-generated answers, analytical insights, and data-driven observations.

It combines SQL-based data analysis, Retrieval-Augmented Generation (RAG), and Agentic AI to provide an interactive business intelligence experience.

The system uses an AI agent to select the appropriate analysis tool based on the uploaded file, allowing structured datasets to be analysed through SQL and PDF documents through RAG-based retrieval.

## Key Features

- **Dataset Upload:** Upload datasets in CSV, Excel, JSON, and TSV formats.
- **PDF Document Upload:** Upload PDF documents for document-based question answering.
- **Exploratory Data Analysis:** Generate statistical summaries, missing-value analysis, and data quality insights.
- **Natural Language Querying:** Ask questions about uploaded data without manually writing SQL queries.
- **SQL-Based Analysis:** Generate and execute SQL queries against uploaded datasets stored in PostgreSQL.
- **AI-Powered Insights:** Obtain understandable answers and analytical observations from actual dataset values.
- **Agentic AI:** Automatically select the appropriate SQL or document retrieval tool based on the uploaded file.
- **RAG-Based Document Understanding:** Retrieve relevant information from PDF documents using semantic vector search.
- **Gemini Embeddings:** Generate document and query embeddings using Google's Gemini embedding model.
- **Redis Caching:** Cache previously generated answers to improve response efficiency.
- **Background Processing:** Process uploaded datasets and PDF documents in the background.
- **Dataset Preview:** View uploaded dataset columns and sample records.
- **Interactive Web Dashboard:** Access application features through an HTML, CSS, and JavaScript interface.
- **REST API Integration:** Expose backend functionality through FastAPI endpoints.

## Technology Stack

| Category               | Technologies                         |
| ---------------------- | ------------------------------------ |
| Programming Language   | Python 3.11                          |
| Backend Framework      | FastAPI                              |
| Frontend               | HTML, CSS, JavaScript                |
| Relational Database    | PostgreSQL                           |
| Caching                | Redis (Upstash)                      |
| Large Language Model   | Groq – openai/gpt-oss-120b           |
| Embedding Model        | Google Gemini – gemini-embedding-001 |
| Agentic AI             | LangChain, LangGraph                 |
| Retrieval Architecture | Retrieval-Augmented Generation (RAG) |
| Vector Database        | ChromaDB                             |
| Data Analysis          | Pandas                               |
| PDF Processing         | PyMuPDF                              |
| API Testing            | Postman, FastAPI Swagger             |
| Version Control        | Git, GitHub                          |
| Deployment             | Render                               |

## System Architecture

The application follows a modular architecture consisting of a web frontend, FastAPI backend, AI agent, relational database, vector database, and caching layer.

```mermaid
flowchart TD
    A[Manager / User] --> B[Web Dashboard]
    B --> C[FastAPI Backend]

    C --> D[File Upload and Processing]

    D --> E[Structured Dataset]
    D --> F[PDF Document]

    E --> G[PostgreSQL]
    F --> H[Document Chunking]
    H --> I[Gemini Embeddings]
    I --> J[ChromaDB]

    C --> K[LangGraph AI Agent]

    K --> L[SQL Analysis Tool]
    K --> M[RAG Document Analysis Tool]

    L --> G
    M --> J

    K --> N[Groq LLM]
    G --> O[SQL Analysis Results]
    J --> P[Retrieved Document Context]

    O --> N
    P --> N

    C --> Q[Upstash Redis Cache]

    N --> R[AI Generated Response]
    R --> B
```

## Project Workflow

1. The manager accesses the BizAnalytics AI web dashboard.
2. The manager uploads a structured business dataset or PDF document.
3. The FastAPI backend validates the uploaded file and starts background processing.
4. Structured datasets are processed using Pandas and stored in PostgreSQL.
5. PDF documents are extracted, divided into smaller chunks, converted into embeddings using Gemini, and stored in ChromaDB.
6. The manager asks a question using natural language.
7. The LangGraph agent identifies the uploaded file type and selects the appropriate analysis tool.
8. For structured datasets, the SQL analysis tool retrieves information from PostgreSQL.
9. For PDF documents, the RAG tool retrieves relevant document chunks from ChromaDB.
10. The Groq LLM generates an understandable response using the analysis results or retrieved document context.
11. Redis checks for previously cached answers and stores newly generated responses.
12. The final answer is displayed on the web dashboard.

## Project Structure

```text
AI_Business_Analytics_Agent/
│
├── backend/
│   ├── agents/
│   │   ├── agent.py
│   │   └── sql_tool.py
│   │
│   ├── rag/
│   │   ├── document_processor.py
│   │   ├── response.py
│   │   └── vector_store.py
│   │
│   ├── database.py
│   ├── eda.py
│   ├── file_handler.py
│   ├── main.py
│   └── redis_client.py
│
├── frontend/
│   ├── index.html
│   ├── script.js
│   └── style.css
│
├── tests/
├── uploads/
├── vector_db/
│
├── .env
├── .gitignore
├── README.md
├── requirements.txt
└── business_database_setup.sql
```

**Note:** The `.env` file contains sensitive credentials and should not be committed to GitHub. The `uploads/` and `vector_db/` directories contain application data and are generated or used at runtime.

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/harshadapadwal0305/AI_Business_Analytics_Agent.git

cd AI_Business_Analytics_Agent
```

### 2. Create and Activate the Conda Environment

```bash
conda create -n business_agent python=3.11

conda activate business_agent
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root directory.

Add the following environment variable names:

```env
# Groq API
GROQ_API_KEY=your_groq_api_key

# Gemini API
GEMINI_API_KEY=your_gemini_api_key

# PostgreSQL Database
DB_HOST=localhost
DB_NAME=business_analytics_db
DB_USER=postgres
DB_PASSWORD=your_database_password
DB_PORT=5432

# Upstash Redis
UPSTASH_REDIS_REST_URL=your_redis_url
UPSTASH_REDIS_REST_TOKEN=your_redis_token
```

Replace the example values with your actual credentials.

Never upload API keys, database passwords, or private connection details to GitHub.

### 5. Configure PostgreSQL

- Install and start PostgreSQL.
- Create the required project database.
- Configure the PostgreSQL connection details in `.env`.
- Run `business_database_setup.sql` if you want to create the example business tables and records.

### 6. Configure Upstash Redis

- Create an Upstash Redis database.
- Obtain its REST URL and REST token.
- Configure both values in the `.env` file.

### 7. Run the Application

From the project root directory, execute:

```bash
uvicorn backend.main:app --reload
```

The application will be available at:

- **Web Dashboard:** http://127.0.0.1:8000
- **FastAPI Swagger Documentation:** http://127.0.0.1:8000/docs

## API Documentation

The application exposes REST API endpoints for file uploads, dataset preview, analytics, upload status, and AI-powered question answering.

| Method | Endpoint                     | Description                      |
| ------ | ---------------------------- | -------------------------------- |
| GET    | `/`                          | Access the web dashboard         |
| POST   | `/upload_dataset`            | Upload a dataset or PDF document |
| GET    | `/upload_status/{file_id}`   | Check file processing status     |
| GET    | `/dataset_preview/{file_id}` | Preview uploaded dataset records |
| GET    | `/analytics/{file_id}`       | Retrieve dataset analytics       |
| POST   | `/ask_question`              | Ask questions using SQL or RAG   |

### Example: Upload Dataset

**Endpoint:** `POST /upload_dataset`

Request type: `multipart/form-data`

Form field: `file`

The backend generates a unique file ID automatically and returns it in the upload response.

### Example: Ask a Question

**Endpoint:** `POST /ask_question`

Request body:

```json
{
  "question": "What is the average age of patients?",
  "file_id": "FILE_ID_FROM_UPLOAD_RESPONSE"
}
```

Replace `FILE_ID_FROM_UPLOAD_RESPONSE` with the actual file ID returned by the upload API.

The AI agent identifies the uploaded file type and selects the appropriate SQL or RAG analysis tool.

For complete API request and response details, refer to the FastAPI Swagger documentation.

## Testing

The application has been tested using Postman, the FastAPI interactive documentation, and the deployed web dashboard.

Testing includes:

- Structured dataset upload and processing.
- PDF upload and document processing.
- Dataset preview and analytics generation.
- Natural language SQL question answering.
- PDF-based RAG question answering.
- AI agent tool selection.
- Redis cache hit and cache miss verification.
- Empty file and invalid dataset validation.
- Unsupported file format validation.
- Invalid file ID handling.
- API response and error handling.

## Deployment

BizAnalytics AI is deployed using **Render**, a Platform as a Service (PaaS) hosting platform.

The deployed application provides access to the web dashboard and backend API endpoints.

The application uses PostgreSQL for structured dataset storage and Upstash Redis for caching.

PDF files and ChromaDB vector data use the application's runtime filesystem. Since the deployed environment uses temporary filesystem storage, PDF documents may need to be uploaded again after an instance restart.

## Future Enhancements

- Expand analytical visualizations and reporting capabilities.
- Improve support for additional business document formats.
- Enhance AI-generated business recommendations.
- Improve scalability and processing performance.
- Extend business intelligence and decision-support functionality.

## Author

**Harshada Padwal**

Developed as part of an internship project.

**Project:** AI Business Analytics & Decision Support Agent

**Application Name:** BizAnalytics AI
