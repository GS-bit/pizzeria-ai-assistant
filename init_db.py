"""
Database initialization script.
"""

from database import Base, SessionLocal, engine
from seed_db import seed_database
import models

def main() -> None:
    """
    Initialize the database by creating all tables defined in the models.
    """

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session)
        
    print("Database 'pizzeria.db' initialized successfully!")

if __name__ == "__main__":
    main()