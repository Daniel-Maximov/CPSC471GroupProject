from django.db import models

# This project does not use Django's ORM.
# The database schema is defined in schema.sql, and every query is raw SQL
# in src/queries/, run through django.db.connection.cursor().