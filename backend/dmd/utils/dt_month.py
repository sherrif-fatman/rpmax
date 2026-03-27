#Shared helpers
from datetime import date, datetime
from django.db.models import Max
from dmd.models.maindb import DtMonthlyPrice


def first_of_month(d: date) -> date:
    return date(d.year, d.month, 1)


def default_dt_month() -> date:
    """
    Prefer current month if DT monthly data exists for it.
    Otherwise fall back to latest available month in DtMonthlyPrice.
    """
    current = first_of_month(date.today())

    has_current = DtMonthlyPrice.objects.filter(month=current).exists()
    if has_current:
        return current

    latest = DtMonthlyPrice.objects.aggregate(m=Max("month"))["m"]
    return latest or current


def parse_month_param_or_default(month_param: str | None) -> date:
    if month_param:
        dt = datetime.strptime(month_param, "%Y-%m")
        return date(dt.year, dt.month, 1)

    return default_dt_month()