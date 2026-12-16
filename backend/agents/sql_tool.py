
import re
import json
import time
from uuid import UUID
from functools import wraps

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


MAX_RESULT_ROWS = 100
FETCH_RESULT_ROWS = MAX_RESULT_ROWS + 1
MAX_SQL_RETRIES = 2


# --------------------------------------------------
# 0. Timing helper
# --------------------------------------------------

def log_execution_time(task_name):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            start_time = time.perf_counter()

            try:
                return function(*args, **kwargs)

            finally:
                elapsed_time = time.perf_counter() - start_time

                print(
                    f"[TIMING] {task_name}: "
                    f"{elapsed_time:.2f} seconds"
                )

        return wrapper

    return decorator


# --------------------------------------------------
# 1. Detect dataset structure questions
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
# 2. Detect missing-value questions
# --------------------------------------------------

def is_missing_value_question(question):

    patterns = [
        r"\bmissing\s+values?\b",
        r"\bnull\s+values?\b",
        r"\bnulls\b",
        r"\bempty\s+values?\b",
        r"\bblank\s+values?\b",
        r"\bmissing\s+data\b",
        r"\bincomplete\s+data\b",
        r"\bdata\s+completeness\b"
    ]

    return any(
        re.search(pattern, question.lower())
        for pattern in patterns
    )


# --------------------------------------------------
# 3. Handle temporary Groq rate limits
# --------------------------------------------------

def invoke_llm(prompt, task_name):

    total_start = time.perf_counter()

    for attempt in range(3):

        attempt_start = time.perf_counter()

        try:

            response = llm.invoke(prompt)

            attempt_time = time.perf_counter() - attempt_start

            print(
                f"[TIMING] Groq {task_name} "
                f"(attempt {attempt + 1}): "
                f"{attempt_time:.2f} seconds"
            )

            print(
                f"[TIMING] Total Groq {task_name}: "
                f"{time.perf_counter() - total_start:.2f} seconds"
            )

            return response

        except Exception as error:

            attempt_time = time.perf_counter() - attempt_start

            print(
                f"[TIMING] Groq {task_name} "
                f"(failed attempt {attempt + 1}): "
                f"{attempt_time:.2f} seconds"
            )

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

            print(
                f"[TIMING] Total Groq {task_name}: "
                f"{time.perf_counter() - total_start:.2f} seconds"
            )

            if is_rate_limit:

                raise RuntimeError(
                    "The AI service is temporarily rate-limited. "
                    "Please wait a little and try again."
                ) from error

            raise RuntimeError(
                f"Unable to complete {task_name}. Please try again."
            ) from error


# --------------------------------------------------
# 4. Calculate missing values directly using PostgreSQL
# --------------------------------------------------

def analyze_missing_values(table_name, columns):

    start_time = time.perf_counter()

    missing_counts = {}

    with engine.connect() as connection:

        for column in columns:

            column_name = column["name"].replace('"', '""')

            query = text(
                f'''
                SELECT COUNT(*)
                FROM "{table_name}"
                WHERE "{column_name}" IS NULL
                '''
            )

            count = connection.execute(query).scalar_one()

            missing_counts[column["name"]] = count

    total_missing = sum(missing_counts.values())

    answer = (
        "**Dataset Missing Value Analysis**\n\n"
        f"**Total Missing Values: {total_missing:,}**\n\n"
        "| Column | Missing Values |\n"
        "|---|---:|\n"
    )

    for column_name, count in missing_counts.items():

        answer += f"| {column_name} | {count:,} |\n"

    if total_missing == 0:
        answer += "\nNo missing values were found in the dataset."

    print(
        f"[TIMING] PostgreSQL missing-value analysis: "
        f"{time.perf_counter() - start_time:.2f} seconds"
    )

    return answer, "Direct PostgreSQL missing-value analysis"


# --------------------------------------------------
# 5. Validate generated SQL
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

    if len(queries) != 1:
        raise ValueError("Only one SQL statement is allowed")

    query = queries[0]

    allowed_queries = (
        exp.Select,
        exp.Union,
        exp.Intersect,
        exp.Except
    )

    if not isinstance(query, allowed_queries):
        raise ValueError("Only SELECT queries are allowed")

    if query.find(exp.Into):
        raise ValueError("SELECT INTO is not allowed")

    cte_names = {
        cte.alias_or_name.lower()
        for cte in query.find_all(exp.CTE)
    }

    dataset_found = False

    for table in query.find_all(exp.Table):

        name = table.name.lower()

        schema = table.db.lower() if table.db else ""
        catalog = table.catalog.lower() if table.catalog else ""

        if name in cte_names and not schema and not catalog:
            continue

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
# 6. Apply safe result limit
# --------------------------------------------------

def apply_result_limit(query):

    limit_clause = query.args.get("limit")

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

    while isinstance(limit_expression, exp.Paren):
        limit_expression = limit_expression.this

    if (
        isinstance(limit_expression, exp.Literal)
        and limit_expression.is_number
        and str(limit_expression.this).isdigit()
    ):

        requested_limit = int(limit_expression.this)

        if 0 < requested_limit < MAX_RESULT_ROWS:
            return query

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
# 7. Clean generated SQL
# --------------------------------------------------

def clean_sql(sql_query):

    sql_query = sql_query.strip()

    sql_query = re.sub(
        r"^```(?:sql)?\s*|\s*```$",
        "",
        sql_query,
        flags=re.IGNORECASE
    ).strip()

    return sql_query.rstrip(";").strip()


# --------------------------------------------------
# 8. Generate PostgreSQL-compatible SQL
# --------------------------------------------------

def generate_sql(question, column_info, table_name):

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
6. Preserve exact column names and spelling.
7. Use GROUP BY, HAVING and ORDER BY when required.
8. You may use CTEs, subqueries and window functions.
9. Never access other database tables.
10. Never generate database modification commands.
11. Do not invent column names.
12. Do not add an arbitrary LIMIT.
13. Use LIMIT when the user requests a specific number.
14. Return only the SQL query.

POSTGRESQL NUMERIC RULES:

15. When rounding a calculated decimal value to a
    specified number of decimal places, cast the
    calculation to NUMERIC before using ROUND.

    Correct example:
    ROUND((calculation)::NUMERIC, 2)

    Incorrect example:
    ROUND(calculation, 2) when calculation is DOUBLE PRECISION.

16. For percentage changes, use:
    ROUND(
        (100.0 * (current_value - previous_value)
        / NULLIF(previous_value, 0))::NUMERIC,
        2
    )

17. For year-wise trends, use the actual year column
    and calculate percentage changes only when appropriate.


18. When calculating AVG(column) for ranking or comparing
    groups, exclude NULL values from the calculation.

19. When the user asks for the top N or bottom N groups
    based on an aggregate calculation, exclude groups
    where that aggregate is NULL.

20. For average, sum, minimum or maximum calculations,
    do not treat NULL values as zero.

21. Ensure that the returned groups contain valid values
    for the metric being ranked.

Do not assume that the dataset contains payroll
or employee columns.
"""

    response = invoke_llm(
        prompt,
        "SQL query generation"
    )

    sql_query = clean_sql(response.content)

    if not sql_query:
        raise ValueError(
            "The AI could not generate a SQL query. "
            "Please rephrase your question."
        )

    return sql_query


# --------------------------------------------------
# 9. Execute SQL safely with correction attempts
# --------------------------------------------------

def execute_sql_with_retry(sql_query, table_name):

    last_error = None

    for attempt in range(MAX_SQL_RETRIES + 1):

        execution_start = time.perf_counter()

        print("Generated SQL:", repr(sql_query))

        # Validate before execution
        parsed_query = validate_sql(
            sql_query,
            table_name
        )

        parsed_query = apply_result_limit(parsed_query)

        final_sql = parsed_query.sql(
            dialect="postgres"
        )

        print("Final SQL:", repr(final_sql))

        try:

            with engine.connect() as connection:

                with connection.begin():

                    connection.execute(
                        text("SET TRANSACTION READ ONLY")
                    )

                    connection.execute(
                        text("SET LOCAL statement_timeout = '30s'")
                    )

                    result = connection.execute(
                        text(final_sql)
                    )

                    fetched_rows = [
                        dict(row)
                        for row in result.mappings().fetchmany(
                            FETCH_RESULT_ROWS
                        )
                    ]

                    results_truncated = (
                        len(fetched_rows) > MAX_RESULT_ROWS
                    )

                    rows = fetched_rows[:MAX_RESULT_ROWS]

            print(
                f"[TIMING] PostgreSQL SQL execution "
                f"(attempt {attempt + 1}): "
                f"{time.perf_counter() - execution_start:.2f} seconds"
            )

            return rows, final_sql, results_truncated

        except Exception as error:

            print(
                f"[TIMING] SQL execution attempt "
                f"{attempt + 1} failed after "
                f"{time.perf_counter() - execution_start:.2f} seconds"
            )

            last_error = error

            print("SQL Execution Error:", error)

            if attempt >= MAX_SQL_RETRIES:
                break

            # Ask the LLM to correct the failed SQL query
            correction_prompt = f"""
You are an expert PostgreSQL developer.

The following SQL query failed during execution.

Original SQL:
{final_sql}

PostgreSQL error:
{str(error)}

Available dataset table:
"{table_name}"

IMPORTANT:

1. Correct the SQL execution error.
2. Keep the original analytical objective unchanged.
3. Use PostgreSQL-compatible syntax.
4. Use only the uploaded dataset table.
5. Do not invent columns.
6. Use NUMERIC casts before ROUND(value, decimal_places).
7. Return exactly one corrected SELECT statement.
8. Do not include explanations or Markdown code fences.

Return only the corrected SQL.
"""

            response = invoke_llm(
                correction_prompt,
                "SQL query correction"
            )

            sql_query = clean_sql(response.content)

            if not sql_query:
                break

            print(
                f"SQL correction attempt {attempt + 1}"
            )

    print("Final SQL failure:", last_error)

    raise ValueError(
        "Unable to execute the generated SQL query after "
        "automatic correction. Please try again."
    ) from last_error


# --------------------------------------------------
# 10. Analyze uploaded business dataset
# --------------------------------------------------

@log_execution_time("Total dataset analysis")

def analyze_dataset(question, file_id):

    if not question or not question.strip():
        raise ValueError("Please enter a question")

    try:
        file_id = str(UUID(str(file_id).strip()))

    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid file ID")

    table_name = "dataset_" + file_id.replace("-", "")

    inspector = inspect(engine)

    if not inspector.has_table(table_name, schema="public"):
        raise ValueError("Uploaded dataset not found")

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

    # Handle schema questions directly
    if is_schema_question(question):

        answer = (
            "**Dataset Structure**\n\n"
            f"Total columns: {len(column_info)}\n\n"
            "| # | Column Name | Data Type |\n"
            "|---|-------------|-----------|\n"
        )

        for index, column in enumerate(column_info, start=1):

            column_name = column["name"].replace("|", "\\|")

            answer += (
                f"| {index} | {column_name} "
                f"| {column['data_type']} |\n"
            )

        answer += (
            "\nThese columns and data types were retrieved "
            "directly from PostgreSQL."
        )

        return answer, "PostgreSQL schema lookup (no SQL query required)"

    # Handle missing-value questions directly
    if is_missing_value_question(question):

        return analyze_missing_values(
            table_name,
            columns
        )

    # Generate SQL
    sql_query = generate_sql(
        question,
        column_info,
        table_name
    )

    # Execute SQL, with automatic correction if necessary
    rows, final_sql, results_truncated = execute_sql_with_retry(
        sql_query,
        table_name
    )

    formatted_results = json.dumps(
        rows,
        default=str,
        ensure_ascii=False,
        indent=2
    )

    if results_truncated:

        result_note = (
            f"More than {MAX_RESULT_ROWS} rows matched. "
            f"Only the first {MAX_RESULT_ROWS} are shown."
        )

    else:

        result_note = f"Total rows returned: {len(rows)}."

    # Generate answer with business insights
    answer_prompt = f"""
You are an AI Business Analytics and Decision Support Assistant.

Answer the user's question accurately using the actual
PostgreSQL results.

User question:
{question}

Available dataset columns:
{column_info}

SQL query executed:
{final_sql}

Result information:
{result_note}

Actual PostgreSQL results:
{formatted_results}

ANSWERING RULES:

1. Use only the actual SQL results provided.
2. Never invent or change numerical values.
3. Do not calculate unsupported statistics.
4. Do not confuse COUNT(*) with distinct records.
5. Include relevant rows in tables when useful.
6. If results are empty, say no matching records were found.
7. Use simple, professional business language.
8. Never expose internal file IDs.
9. Clearly mention if results are truncated.

10. If a result contains NULL values, explain that the
    corresponding value is unavailable.

11. When presenting a ranking, clearly distinguish
    between valid ranked results and records with
    missing metric values.

12. Never present groups with NULL aggregate values as
    valid ranked positions.


BUSINESS INSIGHTS:

For analytical questions, provide relevant key findings,
trends, potential concerns and practical recommendations
when supported by the results.

Do not force recommendations into simple factual answers.
Do not invent causes or describe correlation as causation.
Do not make conclusions about the entire dataset if results
are truncated.

Provide a clear and professional answer.
"""

    try:

        answer_response = invoke_llm(
            answer_prompt,
            "answer generation"
        )

        answer = answer_response.content.strip()

        if not answer:

            raise RuntimeError(
                "The AI returned an empty answer."
            )

    except Exception as error:

        print("Answer Generation Error:", error)

        answer = (
            "The SQL query executed successfully, but the AI "
            "could not generate a summary.\n\n"
            "Actual database results:\n\n"
            f"```json\n{formatted_results}\n```"
        )

    if results_truncated:

        answer += (
            f"\n\n**Note:** More than {MAX_RESULT_ROWS} rows "
            f"matched this query. Only the first "
            f"{MAX_RESULT_ROWS} rows are shown."
        )

    return answer, final_sql
