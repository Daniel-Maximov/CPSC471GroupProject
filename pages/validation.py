import decimal
from datetime import timezone as dt_timezone

from pages.helper import to_db_datetime

MAX_EXERCISES = 50
MAX_SETS_PER_EXERCISE = 50
MAX_WEIGHT = 1000
MAX_NOTES = 500


def validate_session_json(data):
    """Check the workout JSON from the browser. Raises ValueError with a readable message."""
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    # --- Session ---
    session_start = _require_datetime(data, "startedAt", "Session")
    session_end = _require_datetime(data, "endedAt", "Session")
    if session_end < session_start:
        raise ValueError("Session can't end before it starts.")

    notes = data.get("notes")
    if notes is not None and not isinstance(notes, str):
        raise ValueError("Notes must be text.")
    if notes and len(notes.strip()) > MAX_NOTES:
        raise ValueError(f"Notes can't be longer than {MAX_NOTES} characters.")

    # --- Exercises ---
    exercises = data.get("exercises")
    if not isinstance(exercises, list) or not exercises:
        raise ValueError("A session needs at least one exercise.")
    if len(exercises) > MAX_EXERCISES:
        raise ValueError(f"A session can have at most {MAX_EXERCISES} exercises.")

    for i, ex in enumerate(exercises, start=1):
        if not isinstance(ex, dict):
            raise ValueError(f"Exercise {i} is malformed.")
        _require_positive_int(ex.get("exerciseId"), f"Exercise {i} id")

        sets = ex.get("sets")
        if not isinstance(sets, list) or not sets:
            raise ValueError(f"Exercise {i} needs at least one set.")
        if len(sets) > MAX_SETS_PER_EXERCISE:
            raise ValueError(f"Exercise {i} can have at most {MAX_SETS_PER_EXERCISE} sets.")

        # --- Sets ---
        for j, s in enumerate(sets, start=1):
            label = f"Exercise {i}, set {j}"
            if not isinstance(s, dict):
                raise ValueError(f"{label} is malformed.")

            _require_positive_int(s.get("reps"), f"{label} reps")
            _validate_weight(s.get("weight"), label)

            start = _require_datetime(s, "startedAt", label)
            end = _require_datetime(s, "endedAt", label)
            if end < start:
                raise ValueError(f"{label} can't end before it starts.")
            if start < session_start or end > session_end:
                raise ValueError(f"{label} must happen during the session.")




def _require_datetime(obj, key, label):
    value = obj.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{label} is missing {key}.")
    return to_db_datetime(value)          # raises ValueError if it can't be parsed


def _require_positive_int(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{label} must be a whole number of at least 1.")


def _validate_weight(value, label):

    if value is None:                     # bodyweight exercise
        return

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} weight must be a number.")
    try:
        weight = decimal.Decimal(str(value))

    except decimal.InvalidOperation:
        raise ValueError(f"{label} weight must be a number.")

    if not (0 < weight < MAX_WEIGHT):
        raise ValueError(f"{label} weight must be above 0 and below 10000.")

    if weight != weight.quantize(decimal.Decimal("0.001")):
        raise ValueError(f"{label} weight can have at most 3 decimal places.")

