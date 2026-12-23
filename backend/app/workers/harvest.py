from app.database import database_is_up

if __name__ == "__main__":
    if not database_is_up():
        raise SystemExit("Worker cannot reach the database.")
    print("Worker ready. Harvesting arrives in M2.")
