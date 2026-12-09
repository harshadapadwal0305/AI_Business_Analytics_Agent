
import re
import json
import time
from uuid import UUID

import sqlglot
from sqlglot import exp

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


# Maximum number of rows included in the final answer
MAX_RESULT_ROWS = 100

# Fetch one extra row to detect whether results are truncated
FETCH_RESULT_ROWS = MAX_RESULT_ROWS + 1


# --------------------------------------------------
# 1. Check whether the question is about dataset structure
# --------------------------------------------------

def is_schema_question(question):

    question = question.lower().strip()

    patterns = [
        r"\bcolumn\s+names?\b",
        r"\bfield\s+names?\b",
        r"\b(show|list|display|give|provide)\b.*\b(columns|fields)\b",
        r"\b(what|which)\s+(are\s+)?(the\s+)?(columns|fields)\b",
        r"\b(available|all)\s+(columns|fields)\b",
        r"\bdata\s+types?\b",
        r"\bcolumn\s+types?\b",
        r"\b(dataset|table|file)\s+(schema|structure)\b",
        r"\b(schema|structure)\s+of\b",
        r"\bheaders?\b",
        r"\bheader\s+names?\b"
    ]

    return any(
        re.search(pattern, question)
        for pattern in patterns
    )


# --------------------------------------------------
# 2. Handle temporary Groq rate limits
# --------------------------------------------------

def invoke_llm(prompt, task_name):

    for attempt in range(3):

        try:
            return llm.invoke(prompt)

        except Exception as error:

            error_message = str(error).lower()

            is_rate_limit = (
                "429" in error_message
                or "rate_limit" in error_message
                or "rate limit" in error_message
            )

            if is_rate_limit and attempt < 2:

                wait_time = 2 * (attempt + 1)

                print(
                    f"Groq rate limit reached during {task_name}. "
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)
                continue

            if is_rate_limit:

                raise RuntimeError(
                    "The AI service is temporarily rate-limited. "
                    "Please wait a little and try again."
                ) from error

            raise RuntimeError(
                f"Unable to complete {task_name}. Please try again."
            ) from error


# --------------------------------------------------
# 3. Validate the generated SQL query
# --------------------------------------------------

def validate_sql(sql_query, table_name):

    try:

        queries = [
            query
            for query in sqlglot.parse(
                sql_query,
                read="postgres"
            )
            if query is not None
        ]

    except Exception:

        raise ValueError(
            "Unable to understand the generated SQL query"
        )

    # Allow only one SQL statement
    if len(queries) != 1:

        raise ValueError(
            "Only one SQL statement is allowed"
        )

    query = queries[0]

    # Allow SELECT and analytical set operations
    allowed_queries = (
        exp.Select,
        exp.Union,
        exp.Intersect,
        exp.Except
    )

    if not isinstance(query, allowed_queries):

        raise ValueError(
            "Only SELECT queries are allowed"
        )

    # Prevent SELECT INTO
    if query.find(exp.Into):

        raise ValueError(
            "SELECT INTO is not allowed"
        )

    # Get Common Table Expression names
    cte_names = {
        cte.alias_or_name.lower()
        for cte in query.find_all(exp.CTE)
    }

    dataset_found = False

    # Check every table used in the query
    for table in query.find_all(exp.Table):

        name = table.name.lower()

        schema = (
            table.db.lower()
            if table.db
            else ""
        )

        catalog = (
            table.catalog.lower()
            if table.catalog
            else ""
        )

        # Allow references to CTEs
        if (
            name in cte_names
            and not schema
            and not catalog
        ):
            continue

        # Allow only the uploaded dataset table
        if (
            name == table_name.lower()
            and schema in ("", "public")
            and not catalog
        ):

            dataset_found = True

        else:

            raise ValueError(
                "SQL query can access only the uploaded dataset"
            )

    if not dataset_found:

        raise ValueError(
            "Uploaded dataset table not found in SQL query"
        )

    return query


# --------------------------------------------------
# 4. Apply a safe result limit
# --------------------------------------------------

def apply_result_limit(query):

    limit_clause = query.args.get("limit")

    # Add a limit when the query does not contain one
    if limit_clause is None:

        query.set(
            "limit",
            exp.Limit(
                expression=exp.Literal.number(
                    FETCH_RESULT_ROWS
                )
            )
        )

        return query

    limit_expression = limit_clause.expression

    # Handle parentheses around the limit value
    while isinstance(limit_expression, exp.Paren):

        limit_expression = limit_expression.this

    # Check whether the limit is a positive integer
    if (
        isinstance(limit_expression, exp.Literal)
        and limit_expression.is_number
        and str(limit_expression.this).isdigit()
    ):

        requested_limit = int(limit_expression.this)

        # Preserve smaller limits such as LIMIT 5
        if 0 < requested_limit < MAX_RESULT_ROWS:

            return query

    # Replace LIMIT 0, invalid or excessive limits.
    # One extra row is fetched to detect truncation.
    query.set(
        "limit",
        exp.Limit(
            expression=exp.Literal.number(
                FETCH_RESULT_ROWS
            )
        )
    )

    return query


# --------------------------------------------------
# 5. Analyze uploaded business dataset
# --------------------------------------------------

def analyze_dataset(question, file_id):

    if not question or not question.strip():

        raise ValueError(
            "Please enter a question"
        )

    # Validate file ID
    try:

        file_id = str(UUID(file_id))

    except (ValueError, TypeError, AttributeError):

        raise ValueError(
            "Invalid file ID"
        )

    # Get uploaded dataset table
    table_name = "dataset_" + file_id.replace("-", "")

    inspector = inspect(engine)

    if not inspector.has_table(
        table_name,
        schema="public"
    ):

        raise ValueError(
            "Uploaded dataset not found"
        )

    # Get column names and data types automatically
    columns = inspector.get_columns(
        table_name,
        schema="public"
    )

    column_info = [
        {
            "name": column["name"],
            "data_type": str(column["type"])
        }
        for column in columns
    ]

    # --------------------------------------------------
    # Handle dataset structure questions directly
    # --------------------------------------------------

    if is_schema_question(question):

        answer = (
            "**Dataset Structure**\n\n"
            f"Total columns: {len(column_info)}\n\n"
            "| # | Column Name | Data Type |\n"
            "|---|-------------|-----------|\n"
        )

        for index, column in enumerate(
            column_info,
            start=1
        ):

            column_name = column["name"].replace("|", "\\|")

            answer += (
                f"| {index} | {column_name} "
                f"| {column['data_type']} |\n"
            )

        answer += (
            "\nThese columns and data types were retrieved "
            "directly from the PostgreSQL database."
        )

        return answer, (
            "PostgreSQL schema lookup "
            "(no SQL query required)"
        )

    # --------------------------------------------------
    # Generate SQL query for analytical questions
    # --------------------------------------------------

    prompt = f"""
You are an expert PostgreSQL data analyst.

Generate ONE SQL SELECT statement to answer the user's question.

Uploaded dataset table:
"{table_name}"

Available columns and data types:
{column_info}

User question:
{question}

IMPORTANT RULES:

1. Use only the uploaded dataset table.
2. Use only the available columns.
3. Generate exactly ONE SQL statement.
4. Use PostgreSQL syntax.
5. Use double quotes around column names.
6. Preserve the exact column names and spelling.
7. Use GROUP BY, HAVING and ORDER BY when required.
8. You may use CTEs, subqueries, window functions and UNION ALL
   when they help answer the question.
9. Every actual table reference must refer to the uploaded dataset.
10. Never use other database tables.
11. Never generate INSERT, UPDATE, DELETE, DROP or other
    database modification commands.
12. Do not invent column names.
13. Do not use LIMIT 0.
14. Do not add an arbitrary LIMIT when the user has not
    requested a specific number of records.
15. When the user requests a specific number, use the
    requested LIMIT.
16. Return only the SQL query, without Markdown or explanations.

The dataset may contain any business-related information.
Do not assume that it contains payroll or employee columns.
"""

    response = invoke_llm(
        prompt,
        "SQL query generation"
    )

    sql_query = response.content.strip()

    # Remove Markdown formatting if generated
    sql_query = re.sub(
        r"^```(?:sql)?\s*|\s*```$",
        "",
        sql_query,
        flags=re.IGNORECASE
    ).strip()

    # Remove trailing semicolon
    sql_query = sql_query.rstrip(";").strip()

    if not sql_query:

        raise ValueError(
            "The AI could not generate a SQL query. "
            "Please rephrase your question."
        )

    print("Generated SQL:", repr(sql_query))

    # Validate the query
    parsed_query = validate_sql(
        sql_query,
        table_name
    )

    # Apply safe result limit
    parsed_query = apply_result_limit(parsed_query)

    # Convert corrected query into PostgreSQL SQL
    sql_query = parsed_query.sql(
        dialect="postgres"
    )

    print("Final SQL:", repr(sql_query))

    # --------------------------------------------------
    # Execute SQL query safely
    # --------------------------------------------------

    try:

        with engine.connect() as connection:

            with connection.begin():

                # Make the transaction read-only
                connection.execute(
                    text("SET TRANSACTION READ ONLY")
                )

                # Prevent queries from running indefinitely
                connection.execute(
                    text("SET LOCAL statement_timeout = '30s'")
                )

                result = connection.execute(
                    text(sql_query)
                )

                # Fetch one extra row to detect truncation
                fetched_rows = [
                    dict(row)
                    for row in result.mappings().fetchmany(
                        FETCH_RESULT_ROWS
                    )
                ]

                # Check whether more than 100 rows were returned
                results_truncated = (
                    len(fetched_rows) > MAX_RESULT_ROWS
                )

                # Keep only the first 100 rows
                rows = fetched_rows[:MAX_RESULT_ROWS]

    except Exception as error:

        print("SQL Execution Error:", error)

        raise ValueError(
            "Unable to execute the generated SQL query. "
            "Please try rephrasing your question."
        )

    print("Rows returned:", len(rows))
    print("Results truncated:", results_truncated)

    # --------------------------------------------------
    # Prepare results for the answer generator
    # --------------------------------------------------

    formatted_results = json.dumps(
        rows,
        default=str,
        ensure_ascii=False,
        indent=2
    )

    if results_truncated:

        result_note = (
            f"More than {MAX_RESULT_ROWS} rows matched the query. "
            f"Only the first {MAX_RESULT_ROWS} rows are included "
            "below. Additional rows were omitted."
        )

    else:

        result_note = (
            f"Total rows returned: {len(rows)}. "
            "No additional rows were omitted by the result limit."
        )

    # --------------------------------------------------
    # Generate accurate business answer
    # --------------------------------------------------

    answer_prompt = f"""
You are an AI Business Analytics Assistant.

Your job is to explain database results accurately.

User question:
{question}

Available dataset columns and data types:
{column_info}

SQL query executed:
{sql_query}

Result information:
{result_note}

Actual results returned by PostgreSQL:
{formatted_results}

IMPORTANT INSTRUCTIONS:

1. Answer the user's question using only the actual SQL results.
2. Do not invent values, records or statistics.
3. Never change or estimate numerical values.
4. Preserve the exact numerical values returned by PostgreSQL.
5. Do not calculate additional totals, averages, percentages
   or differences yourself.
6. Do not describe COUNT(*) as a distinct record count.
7. Do not describe COUNT(column) as the total number of records.
8. Explain NULL values only when they appear in the results.
9. Do not assume missing values have been replaced or estimated.
10. Include relevant result rows when presenting a table.
11. Do not make unsupported business conclusions or causal claims.
12. If the results are empty, clearly state that no matching
    records were found.
13. Use simple and professional business language.
14. Do not add information that is not supported by the results.
15. If results were truncated, clearly state that only the first
    {MAX_RESULT_ROWS} rows are shown.
16. When results are truncated, never claim that the table
    contains all matching records or all distinct categories.

Before responding, carefully compare every numerical statement
and table entry with the actual database results.

Provide a clear and accurate answer.
"""

    try:

        answer_response = invoke_llm(
            answer_prompt,
            "answer generation"
        )

        answer = answer_response.content.strip()

        if not answer:
            raise RuntimeError("The AI returned an empty answer.")

    except Exception as error:

        print("Answer Generation Error:", error)

        # SQL has already executed successfully.
        # Return the actual results instead of losing them.
        answer = (
            "The SQL query executed successfully, but the AI "
            "could not generate a summary at this time.\n\n"
            "Here are the actual database results:\n\n"
            f"```json\n{formatted_results}\n```"
        )

    # Always add a clear truncation notice
    # independently of the LLM's response.
    if results_truncated:

        answer += (
            f"\n\n**Note:** More than {MAX_RESULT_ROWS} rows "
            f"matched this query. Only the first "
            f"{MAX_RESULT_ROWS} rows are shown. "
            "Please narrow your question to view a smaller result."
        )

    return answer, sql_query
