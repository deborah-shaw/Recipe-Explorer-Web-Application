from functools import wraps
from flask import jsonify, request, current_app, session, redirect, url_for
from datetime import datetime, timedelta, timezone
import jwt
from app.models import User


# Decorator method to make sure endpoints are jwt protected
def token_required(func):
    @wraps(func)
    def decorated(*args, **kwargs):
        #token = request.args.get('token')
        token = session.get('token')
        if not token:
            return redirect(url_for('user_authen_api.login'))
        try:
            payload = jwt.decode(token, current_app.config['SECRET_KEY'], algorithms= ['HS512', 'HS256'])
            if datetime.fromisoformat(payload['expiration']) < datetime.now(timezone.utc):
                session.clear()
                return redirect(url_for('user_authen_api.login'))
        except Exception as e:
            session.clear()
            return redirect(url_for('user_authen_api.login'))
        current_user = User.query.get(payload['user_id'])
        return func(current_user, *args, **kwargs)
    return decorated


# Decorator method to make sure admin only endpoints are only accessed by admin
def admin_required(func):
    @wraps(func)
    def decorated(current_user, *args, **kwargs):
        if current_user == None:
            return jsonify({"message" : "You must be logged in to access this."}), 403
        if current_user.role != 'admin':
            return jsonify({"message" : "Access denied. Admin privileges only!"}), 403
        return func(current_user, *args, **kwargs)
    return decorated
