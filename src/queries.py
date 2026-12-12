from django.db import connection

# Helper queries



def get_exercise_query():
    with connection.cursor() as cursor:
        cursor.execute(
            """
           SELECT e.Id, e.name
           FROM EXERCISE e
           WHERE e.IsActive = TRUE
           """
        )

        exercises = cursor.fetchall()
        return exercises


def get_member(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT m.Id, m.PreferredUnits
                FROM MEMBER m
                JOIN ACCOUNT a on a.AccountID = m.AccountId
                WHERE m.AccountId = %s
                """,
            [account_id],
        )

        member = cursor.fetchone()
        if (member is None):
            return None
        else:
            return member

def get_exercise_id(exercise_name):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT e.Id
            FROM EXERCISE e
            Where e.Name = %s
            """, [exercise_name]
        )

        row = cursor.fetchone()
        return row[0] if row else None

def get_active_exercises():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT Id, Name, MovementCategory, IsBodyWeight, Description
            FROM EXERCISE
            WHERE IsActive = TRUE
            ORDER BY Name
        """)
        return cursor.fetchall()


