from database import init_db
import logging

logging.basicConfig(level=logging.INFO)
print("Starting Apollo-Grade Migration...")
init_db()
print("Migration completed successfully.")
