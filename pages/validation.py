import decimal
from datetime import date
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

GOAL_TYPES = ("WEIGHT", "TIME")


def validate_goal_json(data, today):
    """Check the goal JSON from the browser. Returns (exercise_id, goal_type, target, deadline).
    Raises ValueError with a readable message."""
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    exercise_id = data.get("exerciseId")
    if isinstance(exercise_id, bool) or not isinstance(exercise_id, int) or exercise_id < 1:
        raise ValueError("Choose an exercise.")

    goal_type = data.get("goalType")
    if goal_type not in GOAL_TYPES:
        raise ValueError("Goal type must be WEIGHT or TIME.")

    raw_target = data.get("targetValue")
    if isinstance(raw_target, bool) or not isinstance(raw_target, (int, float)):
        raise ValueError("Target value must be a number.")
    try:
        target = decimal.Decimal(str(raw_target))
    except decimal.InvalidOperation:
        raise ValueError("Target value must be a number.")
    if not (0 < target < 10000):
        raise ValueError("Target value must be above 0 and below 10000.")
    if target != target.quantize(decimal.Decimal("0.001")):
        raise ValueError("Target value can have at most 3 decimal places.")

    raw_deadline = data.get("deadline")
    try:
        deadline = date.fromisoformat(raw_deadline)
    except (TypeError, ValueError):
        raise ValueError("Deadline must be a date (YYYY-MM-DD).")
    if deadline < today:
        raise ValueError("Deadline can't be in the past.")

    return exercise_id, goal_type, target, deadline

