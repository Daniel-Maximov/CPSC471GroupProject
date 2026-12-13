import decimal
from datetime import date, timedelta
from pages.helper import to_db_datetime

MAX_EXERCISES = 50
MAX_SETS_PER_EXERCISE = 50
MAX_WEIGHT = 1000
MAX_GOAL_SECONDS = 10000            # TargetValue is DECIMAL(7,3), so max 9999.999
MAX_NOTES = 500
MAX_SESSION_LENGTH = timedelta(hours=12)
MAX_CONSTRAINT_TEXT = 255           # MovementLimitation and Notes are VARCHAR(255)
MAX_RESTRICTIONS = 50
SEVERITY_LEVELS = (1, 2, 3, 4)      # 1 = most severe
RESTRICTION_LEVELS = (1, 2)         # 1 = modify, 2 = avoid

def validate_session_json(data):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    # --- Session ---
    session_start = _require_datetime(data, "startedAt", "Session")
    session_end = _require_datetime(data, "endedAt", "Session")
    if session_end < session_start:
        raise ValueError("Session can't end before it starts.")
    if session_end - session_start > MAX_SESSION_LENGTH:
        raise ValueError("A session can't be longer than 12 hours.")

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
        raise ValueError(f"{label} weight must be above 0 and below {MAX_WEIGHT}.")

    if weight != weight.quantize(decimal.Decimal("0.001")):
        raise ValueError(f"{label} weight can have at most 3 decimal places.")

GOAL_TYPES = ("WEIGHT", "TIME")

def validate_goal_json(data, today):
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

    limit = MAX_WEIGHT if goal_type == "WEIGHT" else MAX_GOAL_SECONDS

    if not (0 < target < limit):
        raise ValueError(f"Target value must be above 0 and below {limit}.")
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


# ---------------------------------------------------------------------------
# Health constraints
# ---------------------------------------------------------------------------

def _optional_text(value, label):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")
    value = value.strip()
    if len(value) > MAX_CONSTRAINT_TEXT:
        raise ValueError(f"{label} can't be longer than {MAX_CONSTRAINT_TEXT} characters.")
    return value or None


def _optional_date(value, label):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a date (YYYY-MM-DD).")


def validate_constraint_json(data, today):
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    # --- Type: structural, psychological, or both ---
    is_structural = data.get("isStructural")
    is_psychological = data.get("isPsychological")
    if not isinstance(is_structural, bool) or not isinstance(is_psychological, bool):
        raise ValueError("Constraint type is missing.")
    if not (is_structural or is_psychological):
        raise ValueError("A constraint must be structural, psychological, or both.")

    # --- Psychological subtype: only meaningful when psychological ---
    if is_psychological:
        is_intrapersonal = data.get("isIntrapersonal")
        is_interpersonal = data.get("isInterpersonal")
        if not isinstance(is_intrapersonal, bool) or not isinstance(is_interpersonal, bool):
            raise ValueError("Psychological type is missing.")
        if not (is_intrapersonal or is_interpersonal):
            raise ValueError("A psychological constraint must be intrapersonal, interpersonal, or both.")
    else:
        is_intrapersonal = is_interpersonal = None          # stored as NULL

    # --- Movement limitation: required for structural constraints ---
    movement_limitation = _optional_text(data.get("movementLimitation"), "Movement limitation")
    if is_structural and not movement_limitation:
        raise ValueError("Describe the movement limitation for a structural constraint.")
    if not is_structural:
        movement_limitation = None

    # --- Severity: 1 (severe) to 4 (minimal) ---
    severity = data.get("severityLevel")
    if isinstance(severity, bool) or severity not in SEVERITY_LEVELS:
        raise ValueError("Severity must be 1 (severe) to 4 (minimal).")

    notes = _optional_text(data.get("notes"), "Notes")

    # --- Dates ---
    onset_date = _optional_date(data.get("onsetDate"), "Onset date")
    if onset_date is None:
        raise ValueError("Onset date is required.")
    if onset_date > today:
        raise ValueError("Onset date can't be in the future.")

    expected_resolution_date = _optional_date(data.get("expectedResolutionDate"), "Expected resolution date")
    if expected_resolution_date is not None and expected_resolution_date <= today:
        raise ValueError("Expected resolution date must be in the future.")

    # --- Affected exercises ---
    raw_restrictions = data.get("restrictions", [])
    if not isinstance(raw_restrictions, list):
        raise ValueError("Affected exercises must be a list.")
    if len(raw_restrictions) > MAX_RESTRICTIONS:
        raise ValueError(f"A constraint can affect at most {MAX_RESTRICTIONS} exercises.")

    restrictions, seen = [], set()
    for i, r in enumerate(raw_restrictions, start=1):
        if not isinstance(r, dict):
            raise ValueError(f"Affected exercise {i} is malformed.")
        _require_positive_int(r.get("exerciseId"), f"Affected exercise {i} id")
        level = r.get("restrictionLevel")
        if isinstance(level, bool) or level not in RESTRICTION_LEVELS:
            raise ValueError(f"Affected exercise {i} must be 'Modify' or 'Avoid'.")
        if r["exerciseId"] in seen:
            raise ValueError("Each exercise can only be added once.")
        seen.add(r["exerciseId"])
        restrictions.append((r["exerciseId"], level))

    return {
        "is_structural": is_structural,
        "is_psychological": is_psychological,
        "is_intrapersonal": is_intrapersonal,
        "is_interpersonal": is_interpersonal,
        "movement_limitation": movement_limitation,
        "severity_level": severity,
        "notes": notes,
        "onset_date": onset_date,
        "expected_resolution_date": expected_resolution_date,
        "restrictions": restrictions,
    }

