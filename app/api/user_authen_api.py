from app.api.recipe_mgmt_api import minutes_to_hours, browse_by_rating
from app.extensions import db
from app.models import User, Recipe, RecipeRating
from flask import Flask, render_template, request, jsonify, Blueprint, current_app, session, url_for, redirect
from datetime import datetime, timedelta, timezone
from app.decorators import token_required
from werkzeug.security import check_password_hash, generate_password_hash
import jwt
import re

user_authen_api = Blueprint('user_authen_api', __name__)

email_regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'

@user_authen_api.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == "GET":
        return render_template('signup.html')
    
    if request.method == 'POST':
        username = request.form.get("username", None)
        plain_password = request.form.get("password", None)
        email = request.form.get("email", None)
        role = request.form.get("role", "user")

        if username == None:
            return jsonify({"message" : "Username is required!"}), 404
        elif User.query.filter_by(username=username).first():
            return jsonify({"message" : "Username already exists!"}), 409
    
        if email == None:
            return jsonify({"message" : "Email is required!"}), 404
        elif re.match(email_regex, email) == None:
            return jsonify({"message" : "Invalid email format!"}), 409
        elif User.query.filter_by(email=email).first():
            return jsonify({"message" : "Email already exists!"}), 409
    
        hashed_password = generate_password_hash(plain_password)    # Generate hashed password
        new_user = User(username=username, email=email, password=hashed_password, role=role)
        db.session.add(new_user)
        db.session.commit()
        return jsonify({"message" : "User registered successfully!"}), 201
 

# Authenticates a user and generates a JWT token upon successful login.
@user_authen_api.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username', None)).first()

        # Validate user credentials and render login page with an error message if invalid
        #if not user or user.password != request.form.get('password'):
        if not user or not check_password_hash(user.password, request.form.get('password')):    # Compare with hashed password
            error_message = "Invalid credentials. Please check your username and password."
            return render_template('login.html', error_message=error_message)

        # Generate a JWT token with the user's ID and an expiration time
        token = jwt.encode({
            'user_id': user.id,
            'expiration': str(datetime.now(timezone.utc) + timedelta(seconds=3600))  # Token expires in 3600 secs
        }, current_app.config['SECRET_KEY'])

        # Store token and username in the session
        session['token'] = token
        session['username'] = user.username
        session.permanent = True    # Mark session as permanent

        # if user.role == 'admin':
        #     return jsonify({"message": "You are the admin."})
            
        return redirect(url_for('user_authen_api.dashboard'))


@user_authen_api.route('/logout', methods=['GET'])
@token_required
def logout(current_user):
    # Clear the session to log out the user
    session.clear()
    return redirect(url_for('user_authen_api.login'))


@user_authen_api.route('/')
def index():
    # Combine the queries: Fetch all recipes with their average ratings
    query = db.session.query(
        Recipe,
        db.func.coalesce(db.func.avg(RecipeRating.rating), 0). label("average_rating")
    ).outerjoin(RecipeRating).group_by(Recipe.id)

    # Fetch all recipes
    all_recipes= query.all()

    # Sort by prep_time (ascending) to get the quickest recipes
    sorted_by_prep_time = sorted(all_recipes, key=lambda x: x[0].prep_time)
    quick_recipes = [
        {
            "id": recipe.id,
            "name": recipe.name,
            "category": recipe.category.name,
            "ingredients": recipe.ingredients,
            "prep_time": minutes_to_hours(recipe.prep_time),
            "instructions": recipe.instructions,
            "average_rating": round(float(average_rating), 1)
        }
        for recipe, average_rating in sorted_by_prep_time[:3]    # Top 3 quick recipes
    ]

    # Sort by average_rating (descending) to get the top-rated recipes
    sorted_by_rating = sorted(all_recipes, key=lambda x: float(x[1]), reverse=True)
    top_recipes = [
        {
            "id": recipe.id,
            "name": recipe.name,
            "category": recipe.category.name,
            "ingredients": recipe.ingredients,
            "prep_time": minutes_to_hours(recipe.prep_time),
            "instructions": recipe.instructions,
            "average_rating": round(float(average_rating), 1)
        }
        for recipe, average_rating in sorted_by_rating[:3]  # Top 3 rated recipes
    ]

    return render_template('index.html', quick_recipes=quick_recipes, top_recipes=top_recipes)  # Looks in the 'templates' folder by default


@user_authen_api.route('/dashboard', methods=['GET'])
@token_required
def dashboard(current_user):
    # Retrieve the token from the session
    #token = session.get('token', None)
    #username = session.get('username', None)

    # Retrieve the username directly from current_user (provided by @token_required)
    username = current_user.username

    if current_user.role == 'admin':
        return render_template('dashboard_admin.html', username=username)
    else:
        recipes = Recipe.query.filter_by(user_id=current_user.id).all()

        recipe_list = [
            {
                "id": recipe.id,
                "name": recipe.name,
                "category": recipe.category.name,
                "ingredients": recipe.ingredients,
                "preparation time": minutes_to_hours(recipe.prep_time),
                "instructions": recipe.instructions
            }
            for recipe in recipes
        ]

        #return render_template('dashboard.html', token=token, username=username)
        return render_template('dashboard.html', username=username, recipe_list=recipe_list)
