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


