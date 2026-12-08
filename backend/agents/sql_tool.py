
import os
import re
from uuid import UUID

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from sqlalchemy import inspect, text

from backend.database import engine


load_dotenv()

# Initialize the LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)


# Analyze uploaded business dataset
def analyze_dataset(question, file_id):

    if not question.strip():
        raise ValueError("Please enter a question")

    # Validate file ID
    try:
        file_id = str(UUID(file_id))
    except ValueError:
        raise ValueError("Invalid file ID")

    # Get uploaded dataset table
    table_name = "dataset_" + file_id.replace("-", "")

    inspector = inspect(engine)

    if not inspector.has_table(table_name, schema="public"):
        raise ValueError("Uploaded dataset not found")

    # Get column names
    columns = inspector.get_columns(
        table_name,
        schema="public"
    )

    column_names = [
        column["name"] for column in columns
    ]

    # Generate SQL query
    prompt = f"""
You are a PostgreSQL SQL expert.

Generate one SQL SELECT query to answer the user's question.

Table name: {table_name}

Available columns:
{column_names}

User question:
{question}

Rules:
- Use only the given table and columns.
- Generate only PostgreSQL SELECT queries.
- Do not modify database records.
- Do not use JOIN or other tables.
- Use aggregate functions when required.
- Enclose every column name in double quotes.
- Preserve exact column spelling and capitalization.
- Return only the SQL query.
"""

    response = llm.invoke(prompt)
    sql_query = response.content.strip()

    print("Generated SQL:", repr(sql_query))

    # Remove Markdown formatting
    sql_query = re.sub(
        r"^```(?:sql)?\s*|\s*```$",
        "",
        sql_query,
        flags=re.IGNORECASE
    ).strip()

    sql_query = sql_query.rstrip(";").strip()

    # Basic SQL safety checks
    if any(value in sql_query for value in ["--", "/*", "*/"]):
        raise ValueError("Invalid SQL query")

    if not re.match(r"^SELECT\b", sql_query, re.IGNORECASE):
        raise ValueError("Only SELECT queries are allowed")

    if re.search(
        r"\b(JOIN|UNION|INTERSECT|EXCEPT|WITH)\b",
        sql_query,
        re.IGNORECASE
    ):
        raise ValueError("Only single-table queries are allowed")

    table_pattern = (
        r'\bFROM\s+"?' + re.escape(table_name) + r'"?\b'
    )

    if not re.search(table_pattern, sql_query, re.IGNORECASE):
        raise ValueError("Invalid dataset table in SQL query")

    if len(re.findall(r"\bFROM\b", sql_query, re.IGNORECASE)) != 1:
        raise ValueError("Only single-table queries are allowed")

    # Limit the number of returned records
    if not re.search(r"\bLIMIT\b", sql_query, re.IGNORECASE):
        sql_query += " LIMIT 100"

    # Execute SQL query
    try:
        with engine.connect() as connection:
            with connection.begin():

                connection.execute(
                    text("SET TRANSACTION READ ONLY")
                )

                result = connection.execute(
                    text(sql_query)
                )

                rows = [
                    dict(row)
                    for row in result.mappings().all()
                ]

    except Exception as error:
        print("SQL Error:", error)
        raise ValueError("Unable to execute SQL query")

    # Prepare verified SQL results for the LLM
    answer_prompt = f"""
You are an AI Business Analytics Assistant.

User question:
{question}

Verified SQL query:
{sql_query}

Actual results returned by PostgreSQL:
{rows}

Instructions:
- Explain only the information present in the SQL results.
- Do not calculate totals, percentages, averages or differences yourself.
- Do not change or estimate numerical values.
- Do not invent additional statistics or insights.
- If a calculation is not present in the results, do not report it.
- If no records are found, mention that clearly.
- Use simple business language.
- Use a table or bullet points when useful.

Provide a clear and accurate answer.
"""

    answer = llm.invoke(answer_prompt)

    return answer.content, sql_query
