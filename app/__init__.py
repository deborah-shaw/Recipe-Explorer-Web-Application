from app.extensions import db, bcrypt
from flask import Flask
from datetime import timedelta
from .api.recipe_mgmt_api import recipe_mgmt_api
from .api.user_authen_api import user_authen_api


def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static') # Correct the template folder path
    app.config.from_object("config.Config")

    db.init_app(app)
    bcrypt.init_app(app)

    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(seconds=3600)   # Need to mark session as permanent in login route

    app.register_blueprint(recipe_mgmt_api, url_prefix='/recipes')
    app.register_blueprint(user_authen_api, url_prefix='/users')
    return app
