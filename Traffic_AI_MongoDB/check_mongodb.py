"""Check MongoDB connectivity and initialize the project's collections."""
from database import init_db, get_db

if __name__ == '__main__':
    try:
        init_db()
        db = get_db()
        print('MongoDB connection: OK')
        print('Database:', db.name)
        print('Collections:', ', '.join(sorted(db.list_collection_names())))
    except Exception as exc:
        print('MongoDB connection: FAILED')
        print('Reason:', exc)
        print('Check .env, MONGODB_URI, Atlas IP access, database user and network connection.')
        raise SystemExit(1)
