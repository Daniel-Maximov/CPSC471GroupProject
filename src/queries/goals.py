from django.db import connection

ACTIVE = "ACTIVE"
INACTIVE = "INACTIVE"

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
         date_created, deadline, ACTIVE],
    )
    return cursor.lastrowid
