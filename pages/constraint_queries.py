"""SQL for health constraints, body regions and constraint-aware exercise lists.

Tables are created by sql/health_constraints.sql.
"""
from django.db import connection, transaction

RESTRICTION_LABELS = {"EXCLUDED": "Avoid", "MODIFIED": "Modify"}
PSYCHOLOGICAL_TYPE_LABELS = {"INTRAPERSONAL": "Intrapersonal", "INTERPERSONAL": "Interpersonal"}


# ---------------------------------------------------------------------------
# SQL text
# ---------------------------------------------------------------------------

# Every body region with its full path, e.g. "Lower Body › Leg › Knee".
# Recursive CTE: start at the top-level regions and walk down to their children.
BODY_REGION_PATHS_SQL = """
    WITH RECURSIVE
    region_label AS (
        SELECT RegionId, MIN(Name) AS Name
        FROM BODY_REGION_NAME
        GROUP BY RegionId
    ),
    region_path AS (
        SELECT br.Id, CAST(rl.Name AS CHAR(255)) AS Path
        FROM BODY_REGION br
        JOIN region_label rl ON rl.RegionId = br.Id
        WHERE br.ParentRegionId IS NULL

        UNION ALL

        SELECT child.Id, CONCAT(rp.Path, ' › ', rl.Name)
        FROM region_path rp
        JOIN BODY_REGION child ON child.ParentRegionId = rp.Id
        JOIN region_label rl ON rl.RegionId = child.Id
    )
    SELECT Id, Path
    FROM region_path
    ORDER BY Path
"""

# Every active exercise, with how the member's active constraints restrict it.
# Columns 0-4 match get_active_exercises(), so templates can use either.
#   Restriction is 'EXCLUDED', 'MODIFIED' or NULL (no restriction).
#
# Rules:
#   1. A structural constraint on a region also covers every region inside it
#      (assumption 22), found with a recursive CTE.
#   2. An exercise that targets an affected region is EXCLUDED if that region
#      is a primary target, MODIFIED if secondary.
#   3. For one constraint, the member's own choice in RESTRICTS overrides rule 2.
#   4. Across several constraints, the strictest result wins.
EXERCISES_WITH_RESTRICTIONS_SQL = """
    WITH RECURSIVE
    active_constraints AS (
        SELECT hc.Id AS ConstraintId
        FROM HEALTH_CONSTRAINT hc
        WHERE hc.MemberId = %s AND hc.IsActive = TRUE
    ),
    affected_regions AS (
        SELECT sc.ConstraintId, sc.RegionId
        FROM STRUCTURAL_CONSTRAINT sc
        JOIN active_constraints ac ON ac.ConstraintId = sc.ConstraintId

        UNION ALL

        SELECT ar.ConstraintId, child.Id
        FROM affected_regions ar
        JOIN BODY_REGION child ON child.ParentRegionId = ar.RegionId
    ),
    candidate_restrictions AS (
        SELECT r.ConstraintId, r.ExerciseId, 1 AS IsExplicit,
               CASE r.RestrictionLevel WHEN 'EXCLUDED' THEN 2 ELSE 1 END AS LevelRank
        FROM RESTRICTS r
        JOIN active_constraints ac ON ac.ConstraintId = r.ConstraintId

        UNION ALL

        SELECT ar.ConstraintId, t.ExerciseId, 0 AS IsExplicit,
               CASE WHEN t.IsPrimary THEN 2 ELSE 1 END AS LevelRank
        FROM affected_regions ar
        JOIN TARGETS t ON t.RegionId = ar.RegionId
    ),
    per_constraint AS (
        SELECT ConstraintId, ExerciseId,
               COALESCE(MAX(CASE WHEN IsExplicit = 1 THEN LevelRank END),
                        MAX(LevelRank)) AS LevelRank
        FROM candidate_restrictions
        GROUP BY ConstraintId, ExerciseId
    ),
    per_exercise AS (
        SELECT ExerciseId, MAX(LevelRank) AS LevelRank
        FROM per_constraint
        GROUP BY ExerciseId
    )
    SELECT e.Id, e.Name, e.MovementCategory, e.IsBodyWeight, e.Description,
           CASE pe.LevelRank WHEN 2 THEN 'EXCLUDED' WHEN 1 THEN 'MODIFIED' END AS Restriction
    FROM EXERCISE e
    LEFT JOIN per_exercise pe ON pe.ExerciseId = e.Id
    WHERE e.IsActive = TRUE
    ORDER BY e.Name
"""

MEMBER_CONSTRAINTS_SQL = """
    SELECT hc.Id, hc.OnsetDate, hc.ExpectedResolutionDate, hc.SeverityLevel,
           hc.Notes, hc.IsActive,
           sc.RegionId, sc.MovementLimitation,
           pc.ConstraintId IS NOT NULL AS IsPsychological, pc.Description
    FROM HEALTH_CONSTRAINT hc
    LEFT JOIN STRUCTURAL_CONSTRAINT sc ON sc.ConstraintId = hc.Id
    LEFT JOIN PSYCHOLOGICAL_CONSTRAINT pc ON pc.ConstraintId = hc.Id
    WHERE hc.MemberId = %s
    ORDER BY hc.IsActive DESC, hc.OnsetDate DESC, hc.Id DESC
"""

MEMBER_PSYCHOLOGICAL_TYPES_SQL = """
    SELECT pt.ConstraintId, pt.Type
    FROM PSYCHOLOGICAL_TYPE pt
    JOIN HEALTH_CONSTRAINT hc ON hc.Id = pt.ConstraintId
    WHERE hc.MemberId = %s
    ORDER BY pt.Type
"""

MEMBER_RESTRICTS_SQL = """
    SELECT r.ConstraintId, e.Name, r.RestrictionLevel
    FROM RESTRICTS r
    JOIN HEALTH_CONSTRAINT hc ON hc.Id = r.ConstraintId
    JOIN EXERCISE e ON e.Id = r.ExerciseId
    WHERE hc.MemberId = %s
    ORDER BY e.Name
"""

INSERT_HEALTH_CONSTRAINT_SQL = """
    INSERT INTO HEALTH_CONSTRAINT
        (MemberId, OnsetDate, ExpectedResolutionDate, SeverityLevel, Notes)
    VALUES (%s, %s, %s, %s, %s)
"""

INSERT_STRUCTURAL_SQL = """
    INSERT INTO STRUCTURAL_CONSTRAINT (ConstraintId, RegionId, MovementLimitation)
    VALUES (%s, %s, %s)
"""

INSERT_PSYCHOLOGICAL_SQL = """
    INSERT INTO PSYCHOLOGICAL_CONSTRAINT (ConstraintId, Description)
    VALUES (%s, %s)
"""

INSERT_PSYCHOLOGICAL_TYPE_SQL = """
    INSERT INTO PSYCHOLOGICAL_TYPE (ConstraintId, Type)
    VALUES (%s, %s)
"""

INSERT_RESTRICTS_SQL = """
    INSERT INTO RESTRICTS (ConstraintId, ExerciseId, RestrictionLevel)
    VALUES (%s, %s, %s)
"""

# The MemberId check stops a member resolving someone else's constraint.
RESOLVE_CONSTRAINT_SQL = """
    UPDATE HEALTH_CONSTRAINT
    SET IsActive = FALSE
    WHERE Id = %s AND MemberId = %s AND IsActive = TRUE
"""


# ---------------------------------------------------------------------------
# Functions
# ---------------------------------------------------------------------------

def get_body_regions():
    """[(region_id, "Lower Body › Leg › Knee"), ...]"""
    with connection.cursor() as cursor:
        cursor.execute(BODY_REGION_PATHS_SQL)
        return cursor.fetchall()


def get_exercises_with_restrictions(member_id):
    """[(Id, Name, MovementCategory, IsBodyWeight, Description, Restriction), ...]"""
    with connection.cursor() as cursor:
        cursor.execute(EXERCISES_WITH_RESTRICTIONS_SQL, [member_id])
        return cursor.fetchall()


def get_excluded_exercise_ids(member_id):
    return {row[0] for row in get_exercises_with_restrictions(member_id) if row[5] == "EXCLUDED"}


def create_health_constraint(member_id, data):
    """Insert the constraint, its subclass rows, its types and its restrictions together.

    `data` is HealthConstraintForm.cleaned_data. Returns the new constraint's Id.
    """
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(INSERT_HEALTH_CONSTRAINT_SQL, [
            member_id,
            data["onset_date"],
            data["expected_resolution_date"],
            data["severity_level"],
            data["notes"] or None,
        ])
        constraint_id = cursor.lastrowid

        if data["is_structural"]:
            cursor.execute(INSERT_STRUCTURAL_SQL, [
                constraint_id,
                data["region_id"],
                data["movement_limitation"] or None,
            ])

        if data["is_psychological"]:
            cursor.execute(INSERT_PSYCHOLOGICAL_SQL, [
                constraint_id,
                data["psychological_description"] or None,
            ])
            cursor.executemany(
                INSERT_PSYCHOLOGICAL_TYPE_SQL,
                [[constraint_id, t] for t in data["psychological_types"]],
            )

        if data["restrictions"]:
            cursor.executemany(
                INSERT_RESTRICTS_SQL,
                [[constraint_id, exercise_id, level] for exercise_id, level in data["restrictions"]],
            )

    return constraint_id


def resolve_health_constraint(member_id, constraint_id):
    """Mark a constraint resolved. Returns False if it isn't this member's or is already resolved."""
    with connection.cursor() as cursor:
        cursor.execute(RESOLVE_CONSTRAINT_SQL, [constraint_id, member_id])
        return cursor.rowcount > 0


def get_member_constraints(member_id):
    """The member's constraints, newest active first, as dicts ready for a template."""
    region_paths = dict(get_body_regions())

    with connection.cursor() as cursor:
        cursor.execute(MEMBER_CONSTRAINTS_SQL, [member_id])
        rows = cursor.fetchall()
        cursor.execute(MEMBER_PSYCHOLOGICAL_TYPES_SQL, [member_id])
        type_rows = cursor.fetchall()
        cursor.execute(MEMBER_RESTRICTS_SQL, [member_id])
        restrict_rows = cursor.fetchall()

    types = {}
    for constraint_id, type_code in type_rows:
        types.setdefault(constraint_id, []).append(PSYCHOLOGICAL_TYPE_LABELS.get(type_code, type_code))

    restrictions = {}
    for constraint_id, exercise_name, level in restrict_rows:
        restrictions.setdefault(constraint_id, []).append(
            {"exercise": exercise_name, "level": RESTRICTION_LABELS.get(level, level)}
        )

    constraints = []
    for (constraint_id, onset, expected, severity, notes, is_active,
         region_id, limitation, is_psychological, description) in rows:
        kinds = []
        if region_id is not None:
            kinds.append("Physical")
        if is_psychological:
            kinds.append("Psychological")
        constraints.append({
            "id": constraint_id,
            "onset_date": onset,
            "expected_resolution_date": expected,
            "severity": severity,
            "notes": notes,
            "is_active": bool(is_active),
            "kinds": kinds,
            "region": region_paths.get(region_id) if region_id is not None else None,
            "movement_limitation": limitation,
            "psychological_types": types.get(constraint_id, []),
            "psychological_description": description,
            "restrictions": restrictions.get(constraint_id, []),
        })
    return constraints
