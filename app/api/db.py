from flask import current_app, g
# g - temporary global object for an http request (container that stores data)
# current_app - reference to flask app object

from sqlalchemy.orm import Session

# get_db opens a database session for an http request
def get_db() -> Session:
    if "db" not in g:
        session_factory = current_app.config["SESSION_FACTORY"]
        g.db = session_factory()
    return g.db

# close_db closes a database session for an http request
def close_db(exception=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()
