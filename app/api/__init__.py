# Flask Application Factory
from flask import Flask

from app.api.db import close_db
from app.db.session import SessionLocal, init_db

def create_app(session_factory=None) -> Flask:
    app = Flask(__name__)

    if session_factory is None:
        init_db()
        session_factory = SessionLocal

    app.config["SESSION_FACTORY"] = session_factory
    app.teardown_appcontext(close_db)

    return app
    
