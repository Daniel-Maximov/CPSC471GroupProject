from django.db import connection

# Helper queries

def check_admin_is_active(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT a.AccountId
                FROM ACCOUNT a
                JOIN ADMIN ad ON ad.AccountId = a.AccountId
                WHERE a.AccountId = %s AND a.IsActive = TRUE
                """, [account_id]
        )

        if cursor.fetchone() is None:
            return False
        else:
            return True

def check_member_is_active(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
                SELECT a.AccountId
                FROM ACCOUNT a
                JOIN Member m ON m.AccountId = a.AccountId
                WHERE a.AccountId = %s AND a.IsActive = TRUE
                """, [account_id]
        )

        if cursor.fetchone() is None:
            return False
        else:
            return True

def create_account_query():
    return """
        INSERT INTO ACCOUNT (Username, Firstname, Middlename, Lastname, Email, Passwordhash)
        VALUES (%s, %s, %s, %s, %s, %s)
    """

def create_admin():
    return """
        INSERT INTO ADMIN (AccountId, Role, PermissionLevel, DateHired)
        VALUES (%s, %s, %s, %s)
    """

def create_member():
    return """
        INSERT INTO Member (AccountId, DOB, Sex, Height, TrainingExperienceLevel, PreferredUnits)
        VALUES (%s, %s, %s, %s, %s, %s)
    """

def check_account_query():
    return """
        SELECT AccountId, Passwordhash, IsActive
        FROM ACCOUNT
        WHERE Username = %s
    """

def get_account_type_query():
    return """
        SELECT
            EXISTS (SELECT 1 FROM ADMIN ad WHERE ad.AccountId = a.AccountId) AS IsAdmin,
            EXISTS (SELECT 1 FROM MEMBER m WHERE m.AccountId = a.AccountId) AS IsMember
        FROM ACCOUNT a
        WHERE a.AccountId = %s;
    """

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


