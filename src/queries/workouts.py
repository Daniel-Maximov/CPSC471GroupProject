from collections import defaultdict
from django.db import connection, transaction
from django.utils import timezone

from pages.helper import to_db_datetime, to_kg
from .goals import mark_goals_achieved, mark_goals_failed
from .personal_records import record_personal_records

# ---------------------------------------------------------------------------
# Entry point (owns the transaction)
# ---------------------------------------------------------------------------

def save_workout_session(member_id, session_json, units="kg"):
    with transaction.atomic(), connection.cursor() as cursor:
        session_id = insert_workout_session(cursor, member_id, session_json)
        saved_sets = insert_set_logs(cursor, session_id, session_json["exercises"], units)
        new_prs = record_personal_records(cursor, member_id, saved_sets)
        mark_goals_failed(cursor, member_id, timezone.localdate())
        achieved_goals = mark_goals_achieved(cursor, member_id, saved_sets)
    return session_id, new_prs, achieved_goals


# ---------------------------------------------------------------------------
# Inserts (take the caller's cursor → same transaction)
# ---------------------------------------------------------------------------

def insert_workout_session(cursor, member_id, session_json):
    cursor.execute(
        """
        INSERT INTO WORKOUT_SESSION (MemberId, StartedAt, EndedAt, Notes)
        VALUES (%s, %s, %s, %s)
        """,
        [
            member_id,
            to_db_datetime(session_json["startedAt"]),
            to_db_datetime(session_json["endedAt"]),
            (session_json.get("notes") or "").strip()[:500] or None,
        ],
    )
    return cursor.lastrowid


def insert_set_logs(cursor, session_id, exercises_json, units="kg"):
    saved = []
    set_number = defaultdict(int)

    for exercise in exercises_json:
        exercise_id = int(exercise["exerciseId"])
        for workout_set in exercise["sets"]:
            set_number[exercise_id] += 1
            reps = int(workout_set["reps"])
            weight = to_kg(workout_set["weight"], units)
            started = to_db_datetime(workout_set["startedAt"])
            ended = to_db_datetime(workout_set["endedAt"])

            cursor.execute(
                """
                INSERT INTO SET_LOG
                    (SessionId, ExerciseId, SetNumber, Reps, Weight, StartedAt, EndedAt)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                [session_id, exercise_id, set_number[exercise_id], reps, weight, started, ended],
            )
            saved.append({
                "id": cursor.lastrowid,
                "exercise_id": exercise_id,
                "reps": reps,
                "weight": weight,
                "started_at": started,
                "ended_at": ended,
            })

    return saved

def get_workout_history(member_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT ws.Id, ws.StartedAt, ws.EndedAt, ws.Notes,
                   e.Name, e.IsBodyWeight,
                   sl.SetNumber, sl.Reps, sl.Weight, sl.StartedAt, sl.EndedAt
            FROM WORKOUT_SESSION ws
            JOIN SET_LOG sl  ON sl.SessionId = ws.Id
            JOIN EXERCISE e  ON e.Id = sl.ExerciseId
            WHERE ws.MemberId = %s
            ORDER BY ws.StartedAt DESC, ws.Id DESC, sl.StartedAt, sl.Id
            """,
            [member_id],
        )
        return cursor.fetchall()