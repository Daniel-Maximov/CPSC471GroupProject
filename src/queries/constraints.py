from django.db import connection

# ---------------------------------------------------------------------------
# RESTRICTS.RestrictionLevel and HEALTH_CONSTRAINT.SeverityLevel meanings
# ---------------------------------------------------------------------------

MODIFIED = 1          # member can still do it, with changes
EXCLUDED = 2          # member must avoid it (hidden from the workout page)

RESTRICTION_LABELS = {MODIFIED: "Modify", EXCLUDED: "Avoid"}
SEVERITY_LABELS = {1: "Severe", 2: "Moderate", 3: "Mild", 4: "Minimal"}   # 1 = most severe

# A constraint is active until its expected resolution date has arrived.
# %s is always today's date, passed in from Python (timezone.localdate()).
ACTIVE_CONSTRAINT = "(hc.ExpectedResolutionDate IS NULL OR hc.ExpectedResolutionDate > %s)"


# ---------------------------------------------------------------------------
# Reads (open their own cursor)
# ---------------------------------------------------------------------------

def get_constraints(member_id, today):
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT hc.Id, hc.IsStructural, hc.IsPsychological, hc.IsIntrapersonal,
                   hc.IsInterpersonal, hc.MovementLimitation, hc.OnsetDate,
                   hc.ExpectedResolutionDate, hc.SeverityLevel, hc.Notes
            FROM HEALTH_CONSTRAINT hc
            WHERE hc.MemberId = %s
            ORDER BY {ACTIVE_CONSTRAINT} DESC, hc.SeverityLevel, hc.OnsetDate DESC, hc.Id DESC
            """,
            [member_id, today],
        )
        return cursor.fetchall()


def get_restrictions_for_member(member_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT r.ConstraintId, e.Id, e.Name, r.RestrictionLevel
            FROM RESTRICTS r
            JOIN HEALTH_CONSTRAINT hc ON hc.Id = r.ConstraintId
            JOIN EXERCISE e ON e.Id = r.ExerciseId
            WHERE hc.MemberId = %s
            ORDER BY e.Name
            """,
            [member_id],
        )
        return cursor.fetchall()


def count_active_exercises(exercise_ids):
    if not exercise_ids:
        return 0
    placeholders = ", ".join(["%s"] * len(exercise_ids))
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT(*) FROM EXERCISE WHERE IsActive = TRUE AND Id IN ({placeholders})",
            list(exercise_ids),
        )
        return cursor.fetchone()[0]


def get_excluded_exercise_ids(member_id, today):
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT DISTINCT r.ExerciseId
            FROM RESTRICTS r
            JOIN HEALTH_CONSTRAINT hc ON hc.Id = r.ConstraintId
            WHERE hc.MemberId = %s
              AND r.RestrictionLevel = %s
              AND {ACTIVE_CONSTRAINT}
            """,
            [member_id, EXCLUDED, today],
        )
        return {row[0] for row in cursor.fetchall()}


def get_exercises_with_restrictions(member_id, today):
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT e.Id, e.Name, e.MovementCategory, e.IsBodyWeight, e.Description
            FROM EXERCISE e
            WHERE e.IsActive = TRUE
              AND e.Id NOT IN (
                  SELECT r.ExerciseId
                  FROM RESTRICTS r
                  JOIN HEALTH_CONSTRAINT hc ON hc.Id = r.ConstraintId
                  WHERE hc.MemberId = %s
                    AND r.RestrictionLevel = %s
                    AND {ACTIVE_CONSTRAINT}
              )
            ORDER BY e.Name
            """,
            [member_id, EXCLUDED, today],
        )
        return cursor.fetchall()

def get_exercise_warnings(member_id, today):
    """{exercise_id: {...}} for exercises an active constraint says to modify.
    If several constraints affect one exercise: most severe level, all flags combined."""
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT r.ExerciseId,
                   MIN(hc.SeverityLevel),
                   MAX(hc.IsStructural),
                   MAX(COALESCE(hc.IsIntrapersonal, FALSE)),
                   MAX(COALESCE(hc.IsInterpersonal, FALSE))
            FROM RESTRICTS r
            JOIN HEALTH_CONSTRAINT hc ON hc.Id = r.ConstraintId
            WHERE hc.MemberId = %s
              AND r.RestrictionLevel = %s
              AND {ACTIVE_CONSTRAINT}
            GROUP BY r.ExerciseId
            """,
            [member_id, MODIFIED, today],
        )
        return {
            exercise_id: {
                "severityLevel": severity,
                "severityLabel": SEVERITY_LABELS[severity],
                "isStructural": bool(structural),
                "isIntrapersonal": bool(intrapersonal),
                "isInterpersonal": bool(interpersonal),
            }
            for exercise_id, severity, structural, intrapersonal, interpersonal in cursor.fetchall()
        }

# ---------------------------------------------------------------------------
# Inserts and updates (take the caller's cursor → same transaction)
# ---------------------------------------------------------------------------

def insert_constraint(cursor, member_id, is_structural, is_psychological, is_intrapersonal,
                      is_interpersonal, movement_limitation, onset_date,
                      expected_resolution_date, severity_level, notes):
    cursor.execute(
        """
        INSERT INTO HEALTH_CONSTRAINT
            (MemberId, IsStructural, IsPsychological, IsIntrapersonal, IsInterpersonal,
             MovementLimitation, OnsetDate, ExpectedResolutionDate, SeverityLevel, Notes)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [member_id, is_structural, is_psychological, is_intrapersonal, is_interpersonal,
         movement_limitation, onset_date, expected_resolution_date, severity_level, notes],
    )
    return cursor.lastrowid


def insert_restrictions(cursor, constraint_id, restrictions):
    if not restrictions:
        return
    cursor.executemany(
        """
        INSERT INTO RESTRICTS (ConstraintId, ExerciseId, RestrictionLevel)
        VALUES (%s, %s, %s)
        """,
        [(constraint_id, exercise_id, level) for exercise_id, level in restrictions],
    )


def resolve_constraint(cursor, constraint_id, member_id, today):
    cursor.execute(
        f"""
        UPDATE HEALTH_CONSTRAINT hc
        SET hc.ExpectedResolutionDate = %s
        WHERE hc.Id = %s
          AND hc.MemberId = %s
          AND {ACTIVE_CONSTRAINT}
        """,
        [today, constraint_id, member_id, today],
    )
    return cursor.rowcount == 1