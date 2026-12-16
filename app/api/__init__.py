# Flask Application Factory
from flask import Flask, render_template, redirect, url_for

from app.api.db import close_db
from app.db.session import SessionLocal, init_db

def create_app(session_factory=None) -> Flask:
    app = Flask(__name__)

    if session_factory is None:
        init_db()
        session_factory = SessionLocal

    app.config["SESSION_FACTORY"] = session_factory
    app.teardown_appcontext(close_db)

    # App routes
    @app.route("/")
    def redirect_overview():
        return redirect(url_for("overview"))

    @app.route("/overview")
    def overview():
        return render_template("base.html")

    @app.route("/mentions")
    def mentions():
        return "Mentions - @TODO"

    @app.route("/keywords")
    def keywords():
        return "Keywords - @TODO"

    return app
    
