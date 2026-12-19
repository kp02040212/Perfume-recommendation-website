"""Flask 앱을 조립하는 곳: DB를 준비하고 주소(routes)를 연결한다."""
from flask import Flask

from .database import init_db
from .routes import bp


def create_app():
    app = Flask(__name__)
    init_db()
    app.register_blueprint(bp)
    return app
