from django.db import connection

def get_active_exercises():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name, MovementCategory, IsBodyWeight, Description
            FROM EXERCISE
            WHERE IsActive = TRUE
            ORDER BY Name
            """
        )
        return cursor.fetchall()


def get_exercise_choices():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name
            FROM EXERCISE
            WHERE IsActive = TRUE
            ORDER BY Name
            """
        )
        return cursor.fetchall()

def get_exercise_id(exercise_name):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT Id FROM EXERCISE WHERE Name = %s",
            [exercise_name],
        )
        row = cursor.fetchone()
        return row[0] if row else None

def get_exercises_for_goal_type(is_bodyweight):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name
            FROM EXERCISE
            WHERE IsActive = TRUE
              AND IsBodyWeight = %s
            ORDER BY Name
            """,
            [is_bodyweight],
        )
        return cursor.fetchall()

def insert_exercise(cursor, name, movement_category, is_bodyweight, description,
                    admin_id, date_added):
    cursor.execute(
        """
        INSERT INTO EXERCISE
            (Name, MovementCategory, IsBodyWeight, Description, MaintainedBy, DateAdded)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [name, movement_category, is_bodyweight, description, admin_id, date_added],
    )
    return cursor.lastrowid

def exercise_name_exists(name, exclude_id=None):
    sql = """
        SELECT 1
        FROM EXERCISE
        WHERE LOWER(Name) = LOWER(%s)
    """
    params = [name]
    if exclude_id is not None:
        sql += " AND Id <> %s"
        params.append(exclude_id)

    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone() is not None

def get_all_exercises():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name, MovementCategory, IsBodyWeight, IsActive
            FROM EXERCISE
            ORDER BY Name
            """
        )
        return cursor.fetchall()


def get_exercise(exercise_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, Name, MovementCategory, IsBodyWeight, Description, IsActive
            FROM EXERCISE
            WHERE Id = %s
            """,
            [exercise_id],
        )
        return cursor.fetchone()


def exercise_in_use(exercise_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                EXISTS (SELECT 1 FROM SET_LOG         WHERE ExerciseId = %s)
             OR EXISTS (SELECT 1 FROM GOAL            WHERE ExerciseId = %s)
             OR EXISTS (SELECT 1 FROM PERSONAL_RECORD WHERE ExerciseId = %s)
            """,
            [exercise_id, exercise_id, exercise_id],
        )
        return bool(cursor.fetchone()[0])

def update_exercise(cursor, exercise_id, name, movement_category, is_bodyweight,
                    description, is_active, admin_id):
    cursor.execute(
        """
        UPDATE EXERCISE
        SET Name = %s,
            MovementCategory = %s,
            IsBodyWeight = %s,
            Description = %s,
            IsActive = %s,
            MaintainedBy = %s
        WHERE Id = %s
        """,
        [name, movement_category, is_bodyweight, description, is_active, admin_id, exercise_id],
    )