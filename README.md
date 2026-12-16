# BizAnalytics AI

### AI Business Analytics & Decision Support Agent

## Project Overview

BizAnalytics AI is an AI-powered business analytics and decision-support platform designed to help managers analyse business data and obtain meaningful insights using natural language.

The platform allows users to upload business datasets, ask questions about their data, and receive AI-generated analytical results, business insights, and recommendations.

It combines SQL-based data analysis, Retrieval-Augmented Generation (RAG), and Agentic AI to provide an intelligent and interactive business analysis experience.

## Key Features

- **Dataset Upload:** Upload business datasets in supported formats such as CSV, Excel, JSON, and TSV.
- **PDF Document Upload:** Upload PDF documents for document-based question answering.
- **Exploratory Data Analysis:** Generate dataset summaries, statistical information, and data quality insights.
- **Natural Language Querying:** Ask business questions without manually writing SQL queries.
- **SQL-Based Analysis:** Generate and execute SQL queries against uploaded business datasets and PostgreSQL data.
- **AI Business Insights:** Generate meaningful observations and recommendations from analytical results.
- **Agentic AI:** Intelligently select appropriate tools for SQL analysis and document retrieval.
- **RAG-Based Document Understanding:** Retrieve relevant information from uploaded PDF documents using vector search.
- **Redis Caching:** Cache responses to improve performance and reduce repeated processing.
- **Web Dashboard:** Interact with the system through a web-based interface.
- **API Integration:** Expose application functionality through REST APIs using FastAPI.

## Technology Stack

| Category             | Technologies                   |
| -------------------- | ------------------------------ |
| Programming Language | Python                         |
| Backend Framework    | FastAPI                        |
| Frontend             | HTML, CSS, JavaScript          |
| Database             | PostgreSQL                     |
| Caching              | Redis (Upstash)                |
| Large Language Model | Groq – openai/gpt-oss-120b     |
| Agentic AI           | LangChain, LangGraph           |
| RAG                  | Retrieval-Augmented Generation |
| Vector Database      | ChromaDB                       |
| Data Analysis        | Pandas                         |
| PDF Processing       | PyMuPDF                        |
| API Testing          | Postman                        |
| Version Control      | Git, GitHub                    |

## System Architecture

The application follows a modular architecture consisting of a web frontend, FastAPI backend, database layer, AI agent, and document retrieval system.

```mermaid
flowchart TD
    A[Manager / User] --> B[Web Dashboard]
    B --> C[FastAPI Backend]
    C --> D[Agentic AI - LangGraph]
    D --> E[SQL Analysis Tool]
    D --> F[RAG Retrieval Tool]
    E --> G[PostgreSQL]
    F --> H[ChromaDB Vector Store]
    D --> I[Groq LLM]
    C --> J[Redis Cache]
    G --> K[Analytical Results]
    H --> L[Retrieved Document Context]
    I --> M[AI Generated Response]
    K --> M
    L --> M
    M --> B
```

## Project Workflow

1. The manager accesses the BizAnalytics AI web dashboard.
2. The manager uploads a business dataset or PDF document.
3. The backend processes the uploaded file.
4. Business datasets are prepared for SQL-based analysis, while PDF documents are processed into chunks and stored in the vector database.
5. The manager asks a question in natural language.
6. The AI agent determines the appropriate analysis approach.
7. SQL tools or RAG retrieval tools are used to obtain relevant information.
8. The LLM generates an understandable response.
9. Redis caching helps serve repeated requests efficiently.
10. The result is displayed on the web dashboard.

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
├── vectorDB/
│
├── .env
├── .gitignore
├── README.md
├── requirements.txt
└── business_database_setup.sql
```

_Note: The `.env`, `uploads/`, and `vectorDB/` folders contain local configuration or application data. Sensitive credentials and generated data should not be committed to GitHub._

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

Configure the required credentials using the environment variable names expected by the application:

- Groq API key
- PostgreSQL database connection URL
- Redis connection URL

Use your own credentials. Never publish API keys, passwords, or private connection details on GitHub.

### 5. Configure PostgreSQL

- Install and start PostgreSQL.
- Create the required project database.
- Configure the database connection in `.env`.
- Run `business_database_setup.sql` if you want to create the example business tables and records.

### 6. Configure Redis

Configure your Redis connection using the Redis service credentials in `.env`.

### 7. Run the Application

From the project root directory, execute:

```bash
uvicorn backend.main:app --reload
```

The application will be available at:

**Dashboard:** http://127.0.0.1:8000

**FastAPI Swagger Documentation:** http://127.0.0.1:8000/docs

## API Documentation

The application provides REST API endpoints for dataset uploading, previewing, analytics, and question answering.

| Method | Endpoint                     | Description                    |
| ------ | ---------------------------- | ------------------------------ |
| GET    | `/`                          | Access the web dashboard       |
| POST   | `/upload_dataset`            | Upload a dataset or PDF        |
| GET    | `/dataset_preview/{file_id}` | Preview uploaded dataset       |
| GET    | `/analytics/{file_id}`       | Retrieve dataset analytics     |
| POST   | `/ask_question`              | Ask questions using SQL or RAG |

### Example: Upload Dataset

**Endpoint:** `POST /upload_dataset`

Request type: `multipart/form-data`

Form field: `file`

The API generates a file ID after a successful upload.

### Example: Ask a Question

**Endpoint:** `POST /ask_question`

Request body:

```json
{
  "question": "What are the top 5 job titles by average base pay?",
  "file_id": "FILE_ID_FROM_UPLOAD_RESPONSE"
}
```

Replace `FILE_ID_FROM_UPLOAD_RESPONSE` with the file ID returned by the upload API when making an actual request. Each upload generates its own file ID.

For complete request and response details, open the FastAPI Swagger documentation at `/docs`.

## Testing

The application has been tested using Postman and the FastAPI interactive documentation.

Testing includes:

- Dataset upload and preview.
- Dataset analytics.
- Natural language SQL question answering.
- PDF upload and RAG-based question answering.
- Invalid file ID handling.
- Unsupported file format handling.
- Missing file validation.
- Redis cache hit and cache miss verification.
- API response and error handling.

## Deployment

The application is currently developed and tested in a local environment.

**Planned deployment:** PaaS (Platform as a Service).

Deployment configuration and hosting details will be updated after deployment is completed.

## Future Enhancements

- Deploy the application to a cloud PaaS platform.
- Improve analytical visualizations and reporting.
- Extend business intelligence and decision-support capabilities.
- Improve scalability and performance.

## Author

**Harshada Padwal**

Developed as part of an internship project.

**Project:** AI Business Analytics & Decision Support Agent

**Application Name:** BizAnalytics AI
