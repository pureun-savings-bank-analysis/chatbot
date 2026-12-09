
from __future__ import annotations

from core.data import get_client

COMPANY = "푸른저축은행"
TABLE_NAME = "fisis_indicators_summary"


def get_indicator_value(
    indicator: dict,
    period: str | None = None,
    financial_company: str = COMPANY,
) -> dict:

    if not indicator:
        return {
            "status": "not_found",
            "message": "조회할 지표 정보가 없습니다.",
        }

    required_fields = [
        "table_name",
        "category",
        "code",
        "value_type",
        "unit",
    ]

    if any(not indicator.get(field) for field in required_fields):
        return {
            "status": "invalid_indicator",
            "message": "지표 식별 정보가 불완전합니다.",
        }

    filters = {
        "financial_company": financial_company,
        "table_name": indicator["table_name"],
        "category": indicator["category"],
        "code": indicator["code"],
        "value_type": indicator["value_type"],
        "unit": indicator["unit"],
    }

    print("조회 조건:", filters)

    query = (
        get_client()
        .table(TABLE_NAME)
        .select(
            "financial_company, table_name, category, code, "
            "value, period, value_type, unit, source, "
            "n_banks, calculation_method"
        )
    )

    for column, value in filters.items():
        if column == "category":
            query = query.ilike(column, f"%{value.strip()}")
        else:
            query = query.eq(column, value)

    if period:
        query = query.eq("period", period)
    else:
        query = query.order("period", desc=True)

    response = query.limit(1).execute()

    if not response.data:
        return {
            "status": "not_found",
            "message": "해당 조건에 맞는 FISIS 데이터가 없습니다.",
            "filters": filters,
            "period": period,
        }

    row = response.data[0]

    return {
        "status": "success",
        "financial_company": row["financial_company"],
        "indicator": row["category"],
        "code": row["code"],
        "period": row["period"],
        "value": (
            float(row["value"])
            if row["value"] is not None
            else None
        ),
        "unit": row["unit"],
        "source": row["source"],
        "calculation_method": row["calculation_method"],
        "n_banks": row["n_banks"],
    }

def get_previous_year_period(latest_period: str) -> str:
    year, month = map(int, latest_period.split("."))
    return f"{year - 1}.{month:02d}"

def get_latest_period(indicator: dict) -> str | None:
    if not indicator:
        return None

    query = (
        get_client()
        .table(TABLE_NAME)
        .select("period")
        .eq("financial_company", COMPANY)
        .eq("table_name", indicator["table_name"])
        .eq("category", indicator["category"])
        .eq("code", indicator["code"])
        .eq("value_type", indicator["value_type"])
        .eq("unit", indicator["unit"])
        .order("period", desc=True)
        .limit(1)
        .execute()
    )

    if not query.data:
        return None

    return query.data[0]["period"]


def get_previous_year_value(
    indicator: dict,
    financial_company: str = COMPANY,
) -> dict:
    latest_period = get_latest_period(indicator)

    if not latest_period:
        return {
            "status": "not_found",
            "message": "최신 기준 기간을 찾을 수 없습니다.",
        }

    previous_period = get_previous_year_period(latest_period)

    result = get_indicator_value(
        indicator,
        period=previous_period,
        financial_company=financial_company,
    )

    result["latest_period"] = latest_period
    result["comparison_period"] = previous_period

    return result


def get_metric_comparison(indicator: dict) -> dict:
    latest = get_indicator_value(indicator)

    if latest.get("status") != "success":
        return latest

    previous = get_previous_year_value(indicator)

    average = get_indicator_value(
        indicator,
        period=latest["period"],
        financial_company="타 저축은행 평균",
    )

    if previous.get("status") != "success":
        return {
            "status": "partial_success",
            "latest": latest,
            "previous_year": previous,
            "average": average,
        }

    if average.get("status") != "success":
        return {
            "status": "partial_success",
            "latest": latest,
            "previous_year": previous,
            "average": average,
        }

    change = latest["value"] - previous["value"]

    return {
        "status": "success",
        "indicator": latest["indicator"],
        "unit": latest["unit"],
        "latest": latest,
        "previous_year": previous,
        "average": average,
        "year_over_year_change": round(change, 4),
        "average_gap": round(
            latest["value"] - average["value"], 4
        ),
    }

def get_metric_table_value(
    metric: str,
    period: str | None = None,
    entity: str = "푸른저축은행",
) -> dict:
    """metrics 테이블에서 지표 조회"""

    query = (
        get_client()
        .table("metrics")
        .select(
            "quarter, entity, metric, value, unit, "
            "method, n_banks, source"
        )
        .eq("metric", metric)
        .eq("entity", entity)
    )

    if period:
        query = query.eq("quarter", period)
    else:
        query = query.order("quarter", desc=True)

    response = query.limit(1).execute()

    if not response.data:
        return {
            "status": "not_found",
            "message": "metrics 테이블에 해당 기간의 데이터가 없습니다.",
        }

    row = response.data[0]

    return {
        "status": "success",
        "indicator": row["metric"],
        "period": row["quarter"],
        "value": (
            float(row["value"])
            if row["value"] is not None
            else None
        ),
        "unit": row["unit"],
        "source": row["source"],
        "calculation_method": row["method"],
        "n_banks": row["n_banks"],
    }


def get_metric_table_history(
    metric: str,
    entity: str = "푸른저축은행",
    limit: int = 22,
) -> dict:
    """metrics 테이블에서 지표의 시계열 데이터 조회"""

    response = (
        get_client()
        .table("metrics")
        .select(
            "quarter, entity, metric, value, unit, "
            "method, n_banks, source"
        )
        .eq("metric", metric)
        .eq("entity", entity)
        .order("quarter", desc=False)
        .limit(limit)
        .execute()
    )

    rows = response.data or []

    if not rows:
        return {
            "status": "not_found",
            "message": f"{metric}의 시계열 데이터가 없습니다.",
            "data": [],
        }

    history = [
        {
            "period": row["quarter"],
            "value": (
                float(row["value"])
                if row["value"] is not None
                else None
            ),
            "unit": row["unit"],
            "source": row["source"],
            "calculation_method": row["method"],
        }
        for row in rows
    ]

    return {
        "status": "success",
        "indicator": metric,
        "entity": entity,
        "data": history,
        "count": len(history),
    }
