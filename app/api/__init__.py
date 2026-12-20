# Flask Application Factory
import os

from flask import Flask

from app.api.db import close_db
from app.api.routes_api import api_bp
from app.api.routes_web import web_bp
from app.db.session import SessionLocal, init_db
from app.nlp.analyzer import DEFAULT_MODEL


def create_app(session_factory=None) -> Flask:
    app = Flask(__name__)

    if session_factory is None:
        init_db()
        session_factory = SessionLocal

    app.config["SESSION_FACTORY"] = session_factory
    app.config["SENTIMENT_MODEL"] = os.environ.get("SENTIMENT_MODEL", DEFAULT_MODEL)
    app.teardown_appcontext(close_db)

    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp)

    return app
