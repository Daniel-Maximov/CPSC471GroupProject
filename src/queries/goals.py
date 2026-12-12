from django.db import connection
from pages.helper import WEIGHT_PR, TIME_PR, pr_candidate, local_date

IN_PROGRESS = "IN_PROGRESS"
ACHIEVED = "ACHIEVED"
FAILED = "FAILED"

STATUS_LABELS = {
    IN_PROGRESS: "In progress",
    ACHIEVED: "Successfully achieved",
    FAILED: "Failed",
}

GOAL_TYPE_FOR_RECORD = {WEIGHT_PR: "WEIGHT", TIME_PR: "TIME"}

# ---------------------------------------------------------------------------
# Reads (open their own cursor)
# ---------------------------------------------------------------------------

def get_exercise_for_goal(exercise_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT IsBodyWeight, Name
            FROM EXERCISE
            WHERE Id = %s
              AND IsActive = TRUE
            """,
            [exercise_id],
        )
        row = cursor.fetchone()
        return (bool(row[0]), row[1]) if row else None


def get_goals(member_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT g.Id, e.Name, g.GoalType, g.TargetValue, g.Metric,
                   g.DateCreated, g.Deadline, g.Status
            FROM GOAL g
            JOIN EXERCISE e ON e.Id = g.ExerciseId
            WHERE g.MemberId = %s
            ORDER BY g.DateCreated DESC, g.Id DESC
            """,
            [member_id],
        )
        return cursor.fetchall()

# ---------------------------------------------------------------------------
# Inserts (take the caller's cursor)
# ---------------------------------------------------------------------------

def insert_goal(cursor, member_id, exercise_id, goal_type, target_value, metric,
                date_created, deadline):
    cursor.execute(
        """
        INSERT INTO GOAL
            (MemberId, ExerciseId, GoalType, TargetValue, Metric, DateCreated, Deadline, Status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [member_id, exercise_id, goal_type, target_value, metric,
         date_created, deadline, IN_PROGRESS],
    )
    return cursor.lastrowid

# ---------------------------------------------------------------------------
# Status updates (take the caller's cursor)
# ---------------------------------------------------------------------------

def mark_goals_failed(cursor, member_id, today):
    cursor.execute(
        """
        UPDATE GOAL
        SET Status = %s
        WHERE MemberId = %s
          AND Status = %s
          AND Deadline < %s
        """,
        [FAILED, member_id, IN_PROGRESS, today],
    )
    return cursor.rowcount

def mark_goals_achieved(cursor, member_id, saved_sets):
    """Goals in progress that this session's best sets reached become ACHIEVED."""
    best = {}                                   # (exercise_id, goal_type) -> (value, date)
    for s in saved_sets:
        candidate = pr_candidate(s)             # Epley kg for weighted, seconds for timed
        if candidate is None:
            continue
        record_type, value, _, _ = candidate
        key = (s["exercise_id"], GOAL_TYPE_FOR_RECORD[record_type])
        if key not in best or value > best[key][0]:
            best[key] = (value, local_date(s["ended_at"]))

    achieved = []
    for (exercise_id, goal_type), (value, achieved_on) in best.items():
        cursor.execute(
            """
            SELECT Id
            FROM GOAL
            WHERE MemberId = %s
              AND ExerciseId = %s
              AND GoalType = %s
              AND Status = %s
              AND TargetValue <= %s
              AND Deadline >= %s
            """,
            [member_id, exercise_id, goal_type, IN_PROGRESS, value, achieved_on],
        )
        goal_ids = [row[0] for row in cursor.fetchall()]
        if goal_ids:
            cursor.executemany(
                "UPDATE GOAL SET Status = %s WHERE Id = %s",
                [(ACHIEVED, goal_id) for goal_id in goal_ids],
            )
            achieved += [
                {"goalId": g, "exerciseId": exercise_id, "goalType": goal_type, "value": float(value)}
                for g in goal_ids
            ]
    return achieved