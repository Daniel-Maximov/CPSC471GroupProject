from datetime import timezone as dt_timezone
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from django.utils.dateparse import parse_datetime

KILOGRAM_TO_POUNDS = 2.2046226218
EPLEY_DIVISOR = 30
MAX_RELIABLE_REPS = 12
WEIGHT_PR = "WEIGHT_PR"
TIME_PR = "TIME_PR"
THREE_DECIMALS = Decimal("0.001")

def to_db_datetime(value):
    dt = parse_datetime(value or "")
    if dt is None:
        raise ValueError(f"Invalid timestamp: {value!r}")
    return dt.astimezone(dt_timezone.utc).replace(tzinfo=None)

def display_pr(pr_record, member_preferred_units, PRType):
    if not pr_record:
        return {}

    conversion_factor = 1.0
    y_axis_label = ""

    if (member_preferred_units not in ("kg", "lbs")):
        member_preferred_units = "kg"

    if (member_preferred_units == "lbs" and PRType == "WEIGHT_PR"):
        conversion_factor = KILOGRAM_TO_POUNDS
        y_axis_label = "Weight (lbs)"

    if (member_preferred_units == "kg" and PRType == "WEIGHT_PR"):
        conversion_factor = 1.0
        y_axis_label = "Weight (kg)"

    if (PRType == "TIME_PR"):
        conversion_factor = 1.0
        y_axis_label = "Time (s)"

    y_axis = []
    for row in pr_record:
        y_axis.append(float(row[0]) * conversion_factor)

    x_axis = []
    for row in pr_record:
        x_axis.append(row[1].isoformat())

    chart_data = {
        "x_axis": x_axis,
        "y_axis": y_axis,
        "x_label" : "Date",
        "y_label": y_axis_label,
    }

    return chart_data

def epley_one_rep_max(weight, reps):
    if weight is None or reps is None:
        return None                     # bodyweight set, or missing data

    weight = Decimal(str(weight))
    if weight <= 0 or reps < 1:
        return None

    if reps == 1:
        return weight.quantize(Decimal("0.001"))   # a single rep IS the 1RM

    estimate = weight * (1 + Decimal(reps) / EPLEY_DIVISOR)
    return estimate.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

def to_kg(weight, units):
    if weight is None:
        return None
    weight = Decimal(str(weight))
    if units == "lbs":
        weight = weight / Decimal(str(KILOGRAM_TO_POUNDS))
    return weight.quantize(THREE_DECIMALS)

def from_kg(kg, units):
    if kg is None:
        return None
    kg = Decimal(str(kg))
    value = kg * Decimal(str(KILOGRAM_TO_POUNDS)) if units == "lbs" else kg
    return value.quantize(THREE_DECIMALS)

def pr_candidate(saved_set):
    if saved_set["weight"] is not None:
        if saved_set["reps"] > MAX_RELIABLE_REPS:
            return None
        value = epley_one_rep_max(saved_set["weight"], saved_set["reps"])
        if value is None:
            return None
        return WEIGHT_PR, value, False, saved_set["reps"]

    seconds = (saved_set["ended_at"] - saved_set["started_at"]).total_seconds()
    if seconds <= 0:
        return None
    return TIME_PR, Decimal(str(seconds)).quantize(THREE_DECIMALS), False, None

def local_datetime(naive_utc):
    # Stored times are naive UTC (see to_db_datetime); convert to the app's local time
    return timezone.localtime(naive_utc.replace(tzinfo=dt_timezone.utc))

def local_date(naive_utc):
    return local_datetime(naive_utc).date()