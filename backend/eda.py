
from sqlalchemy import select, func, Integer, Float, Numeric, String, Text
import math


def safe_number(value):
    """Convert database numeric values into JSON-safe numbers."""

    if value is None:
        return None

    number = float(value)

    if not math.isfinite(number):
        return None

    return round(number, 2)


def generate_eda_report(
    connection,
    table,
    numeric_columns,
    category_columns,
    missing_by_column,
    total_rows
):
    """
    Generate an Exploratory Data Analysis report
    using PostgreSQL calculations.
    """

    numeric_statistics = []
    categorical_statistics = []
    missing_details = []
    outlier_summary = []

    # ------------------------------------------
    # 1. MISSING VALUE PERCENTAGES
    # ------------------------------------------

    for column in table.columns:

        missing_count = missing_by_column.get(column.name, 0)

        percentage = (
            (missing_count / total_rows) * 100
            if total_rows > 0 else 0
        )

        missing_details.append({
            "column": column.name,
            "missing_count": missing_count,
            "missing_percentage": round(percentage, 2)
        })

    # ------------------------------------------
    # 2. NUMERIC COLUMN STATISTICS
    # ------------------------------------------

    for column in numeric_columns:

        statistics_query = select(
            func.avg(column),
            func.min(column),
            func.max(column),
            func.stddev_pop(column),
            func.percentile_cont(0.5).within_group(column)
        )

        result = connection.execute(
            statistics_query
        ).one()

        mean_value = safe_number(result[0])
        minimum = safe_number(result[1])
        maximum = safe_number(result[2])
        standard_deviation = safe_number(result[3])
        median_value = safe_number(result[4])

        numeric_statistics.append({
            "column": column.name,
            "mean": mean_value,
            "median": median_value,
            "minimum": minimum,
            "maximum": maximum,
            "standard_deviation": standard_deviation
        })

        # --------------------------------------
        # 3. OUTLIER DETECTION USING IQR
        # --------------------------------------

        quartile_query = select(
            func.percentile_cont(0.25).within_group(column),
            func.percentile_cont(0.75).within_group(column)
        )

        quartiles = connection.execute(
            quartile_query
        ).one()

        q1 = safe_number(quartiles[0])
        q3 = safe_number(quartiles[1])

        outlier_count = 0

        if q1 is not None and q3 is not None:

            iqr = q3 - q1

            lower_bound = q1 - (1.5 * iqr)
            upper_bound = q3 + (1.5 * iqr)

            outlier_query = select(
                func.count()
            ).select_from(table).where(
                column.is_not(None),
                (column < lower_bound) | (column > upper_bound)
            )

            outlier_count = connection.execute(
                outlier_query
            ).scalar_one()

        else:

            lower_bound = None
            upper_bound = None

        outlier_summary.append({
            "column": column.name,
            "outlier_count": int(outlier_count),
            "lower_bound": safe_number(lower_bound),
            "upper_bound": safe_number(upper_bound)
        })

    # ------------------------------------------
    # 4. CATEGORICAL COLUMN ANALYSIS
    # ------------------------------------------

    for column in category_columns:

        unique_query = select(
            func.count(func.distinct(column))
        ).select_from(table)

        unique_count = connection.execute(
            unique_query
        ).scalar_one()

        top_values_query = select(
            column,
            func.count().label("frequency")
        ).where(
            column.is_not(None)
        ).group_by(
            column
        ).order_by(
            func.count().desc()
        ).limit(5)

        top_results = connection.execute(
            top_values_query
        ).all()

        top_values = [
            {
                "value": str(row[0])[:100],
                "count": int(row[1])
            }
            for row in top_results
        ]

        categorical_statistics.append({
            "column": column.name,
            "unique_values": int(unique_count),
            "top_values": top_values
        })

    # ------------------------------------------
    # 5. DUPLICATE RECORD DETECTION
    # ------------------------------------------

    duplicate_rows = 0

    if total_rows > 0 and len(table.columns) > 0:

        grouped_records = (
            select(
                (func.count() - 1).label("extra_records")
            )
            .select_from(table)
            .group_by(*table.columns)
            .having(func.count() > 1)
            .subquery()
        )

        duplicate_query = select(
            func.coalesce(
                func.sum(grouped_records.c.extra_records),
                0
            )
        )

        duplicate_rows = connection.execute(
            duplicate_query
        ).scalar_one()

    duplicate_rows = int(duplicate_rows)

    # ------------------------------------------
    # 6. AUTOMATIC EDA SUMMARY
    # ------------------------------------------

    summary = []

    if total_rows > 0:

        summary.append(
            f"The dataset contains {total_rows:,} records "
            f"and {len(table.columns)} columns."
        )

    if sum(missing_by_column.values()) > 0:

        summary.append(
            f"The dataset contains "
            f"{sum(missing_by_column.values()):,} missing values."
        )

    else:

        summary.append(
            "No missing values were detected."
        )

    if duplicate_rows > 0:

        summary.append(
            f"{duplicate_rows:,} duplicate records were detected."
        )

    else:

        summary.append(
            "No duplicate records were detected."
        )

    total_outliers = sum(
        item["outlier_count"]
        for item in outlier_summary
    )

    if total_outliers > 0:

        summary.append(
            f"{total_outliers:,} potential numeric outliers "
            f"were detected using the IQR method."
        )

    else:

        summary.append(
            "No numeric outliers were detected using the IQR method."
        )

    return {
        "numeric_statistics": numeric_statistics,
        "categorical_statistics": categorical_statistics,
        "missing_details": missing_details,
        "duplicate_rows": duplicate_rows,
        "outlier_summary": outlier_summary,
        "total_outliers": total_outliers,
        "summary": summary
    }
