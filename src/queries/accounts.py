from django.db import connection

# ---------------------------------------------------------------------------
# Checks (open their own cursor)
# ---------------------------------------------------------------------------

def check_admin_is_active(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1
            FROM ACCOUNT a
            JOIN ADMIN ad ON ad.AccountId = a.AccountId
            WHERE a.AccountId = %s AND a.IsActive = TRUE
            """,
            [account_id],
        )
        return cursor.fetchone() is not None


def check_member_is_active(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1
            FROM ACCOUNT a
            JOIN MEMBER m ON m.AccountId = a.AccountId
            WHERE a.AccountId = %s AND a.IsActive = TRUE
            """,
            [account_id],
        )
        return cursor.fetchone() is not None

def username_exists(username):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM ACCOUNT WHERE Username = %s", [username])
        return cursor.fetchone() is not None


def email_exists(email):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM ACCOUNT WHERE Email = %s", [email])
        return cursor.fetchone() is not None

# ---------------------------------------------------------------------------
# Reads (open their own cursor)
# ---------------------------------------------------------------------------

def get_login_account(username):
    with connection.cursor() as cursor:
        cursor.execute(
                """
                SELECT AccountId, Passwordhash, IsActive
                FROM ACCOUNT
                WHERE Username = %s
                """,
            [username],
        )
        return cursor.fetchone()


def get_account_type(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                EXISTS (SELECT 1 FROM ADMIN  ad WHERE ad.AccountId = a.AccountId),
                EXISTS (SELECT 1 FROM MEMBER m  WHERE m.AccountId  = a.AccountId)
            FROM ACCOUNT a
            WHERE a.AccountId = %s
            """,
            [account_id],
        )
        row = cursor.fetchone()
        return (bool(row[0]), bool(row[1])) if row else None


def get_member(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id, PreferredUnits
            FROM MEMBER
            WHERE AccountId = %s
            """,
            [account_id],
        )
        return cursor.fetchone()

def get_admin_id(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT Id
            FROM ADMIN
            WHERE AccountId = %s
            """,
            [account_id],
        )
        row = cursor.fetchone()
        return row[0] if row else None


def get_account_summary(account_id):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT a.IsActive, a.Username, ad.Id IS NOT NULL AS IsAdmin
            FROM ACCOUNT a
            LEFT JOIN ADMIN ad ON ad.AccountId = a.AccountId
            WHERE a.AccountId = %s
            """,
            [account_id],
        )
        row = cursor.fetchone()
        return (bool(row[0]), row[1], bool(row[2])) if row else None

# ---------------------------------------------------------------------------
# Inserts (take the caller's cursor, so they can share one transaction)
# ---------------------------------------------------------------------------

def insert_account(cursor, username, first_name, middle_name, last_name, email, password_hash):
    cursor.execute(
        """
        INSERT INTO ACCOUNT (Username, Firstname, Middlename, Lastname, Email, Passwordhash)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [username, first_name, middle_name, last_name, email, password_hash],
    )
    return cursor.lastrowid


def insert_admin(cursor, account_id, role, permission_level, date_hired):
    cursor.execute(
        """
        INSERT INTO ADMIN (AccountId, Role, PermissionLevel, DateHired)
        VALUES (%s, %s, %s, %s)
        """,
        [account_id, role, permission_level, date_hired],
    )


def insert_member(cursor, account_id, dob, sex, height, experience_level, preferred_units):
    cursor.execute(
        """
        INSERT INTO MEMBER (AccountId, DOB, Sex, Height, TrainingExperienceLevel, PreferredUnits)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        [account_id, dob, sex, height, experience_level, preferred_units],
    )

# ---------------------------------------------------------------------------
# Soft delete accounts
# ---------------------------------------------------------------------------

def deactivate_member_account(cursor, account_id):
    # Only an active member who isn't also an admin
    cursor.execute(
        """
        UPDATE ACCOUNT
        SET IsActive = FALSE
        WHERE AccountId = %s
          AND IsActive = TRUE
          AND EXISTS     (SELECT 1 FROM MEMBER m WHERE m.AccountId = %s)
          AND NOT EXISTS (SELECT 1 FROM ADMIN ad WHERE ad.AccountId = %s)
        """,
        [account_id, account_id, account_id],
    )
    return cursor.rowcount == 1