from django.db import connection
from pages.helper import pr_candidate, local_date


# ---------------------------------------------------------------------------
# Reads (open their own cursor)
# ---------------------------------------------------------------------------

def get_personal_records(member_id, exercise_id, record_type):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT pr.Value, pr.DateAchieved, pr.RecordType
            FROM PERSONAL_RECORD pr
            JOIN EXERCISE e ON e.Id = pr.ExerciseId
            WHERE pr.MemberId = %s
              AND e.Id = %s
              AND pr.RecordType = %s
              AND pr.IsEstimated = FALSE
              AND pr.IsActive = TRUE
              AND e.IsActive = TRUE
            ORDER BY pr.DateAchieved
            """,
            [member_id, exercise_id, record_type],
        )
        return cursor.fetchall()


# ---------------------------------------------------------------------------
# Used while saving a workout (take the caller's cursor → same transaction)
# ---------------------------------------------------------------------------

def get_current_best(cursor, member_id, exercise_id, record_type):
    cursor.execute(
        """
        SELECT MAX(Value)
        FROM PERSONAL_RECORD
        WHERE MemberId = %s AND ExerciseId = %s AND RecordType = %s
          AND IsActive = TRUE AND IsEstimated = FALSE
        """,
        [member_id, exercise_id, record_type],
    )
    return cursor.fetchone()[0]


def record_personal_records(cursor, member_id, saved_sets):
    best = {}           # (exercise_id, record_type) → best value so far
    new_prs = []

    for saved_set in saved_sets:
        candidate = pr_candidate(saved_set)
        if candidate is None:
            continue
        record_type, value, is_estimated, source_reps = candidate

        key = (saved_set["exercise_id"], record_type)
        if key not in best:
            best[key] = get_current_best(cursor, member_id, saved_set["exercise_id"], record_type)
        if best[key] is not None and value <= best[key]:
            continue

        cursor.execute(
            """
            INSERT INTO PERSONAL_RECORD
                (MemberId, ExerciseId, RecordType, Value, DateAchieved,
                 SourceReps, IsEstimated, DerivedFromSetId, IsActive)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
            """,
            [member_id, saved_set["exercise_id"], record_type, value,
             local_date(saved_set["ended_at"]), source_reps, is_estimated, saved_set["id"]],
        )
        best[key] = value
        new_prs.append({"exerciseId": saved_set["exercise_id"], "recordType": record_type,
                        "value": float(value)})

    return new_prs


# ---------------------------------------------------------------------------
# Soft delete (opens its own cursor)
# ---------------------------------------------------------------------------

def deactivate_personal_record(pr_id, member_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE PERSONAL_RECORD
            SET IsActive = FALSE
            WHERE Id = %s
              AND MemberId = %s
            """,
            [pr_id, member_id],
        )
        return cursor.rowcount == 1