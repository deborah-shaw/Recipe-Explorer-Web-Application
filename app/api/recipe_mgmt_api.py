from app.models import Recipe, RecipeCategory, RecipeRating
from app.decorators import token_required, admin_required
from flask import Flask, render_template, jsonify, request, Blueprint, session
import requests
from app.extensions import db

recipe_mgmt_api = Blueprint('recipe_mgmt_api', __name__)

# Recipe Section
@recipe_mgmt_api.route('/add-recipe', methods=['GET', 'POST'])
@token_required
def add_recipe(current_user):
    if request.method == 'POST':
        recipe_name = request.form.get("name", None)
        ingredients = request.form.get("ingredients", "")
        instructions = request.form.get("instructions", "")
        prep_time = request.form.get("prep_time", None)
        category = request.form.get("category", None)
        rating = request.form.get('rating')
        image_url = request.form.get("Image URL")

        chosen_category = RecipeCategory.query.filter_by(name=category).first()
        if not chosen_category:
            return jsonify({"message" : "%s does not exist!" %category}), 404
        prep_time = int(prep_time)
        if prep_time < 0:
            return jsonify({"message" : "Preparation time cannot be negative!"}), 400
        if check_image(image_url):
            return jsonify({"message" : "Invalid image URL!"}), 400
        new_recipe = Recipe(name=recipe_name, ingredients=ingredients, prep_time=prep_time, 
                        category_id=chosen_category.id, instructions=instructions, user_id=current_user.id,image_url=image_url)
        db.session.add(new_recipe)
        db.session.commit()

        new_rating = RecipeRating(recipe_id=new_recipe.id, user_id=current_user.id, rating=rating)
        db.session.add(new_rating)
        db.session.commit()

        recipe_add_msg=f"Recipe '{new_recipe.name}' has been added successfully."
        return render_template('add_recipe.html', recipe_add_msg=recipe_add_msg)
    return render_template('add_recipe.html')    # If GET request, render the login page


@recipe_mgmt_api.route('/update-recipe/', methods=['GET', 'POST'])
@token_required
def update_recipe(current_user):
    if request.method == 'GET':
        # Get recipe_id from query parameters
        recipe_id = request.args.get('recipe_id')
        if not recipe_id:
            return jsonify({"message": "Recipe ID is required."}), 400
        
        # Fetch the recipe
        recipe = Recipe.query.get(recipe_id)

        # Check if the recipe exists and if the logged-in user is the creator
        if not recipe:
            return jsonify({"message": "Recipe not found."}), 404
        if recipe.user_id != current_user.id:
            return jsonify({"message": "Access denied. Only the creators can delete their recipes."}), 404
        
        # Fetch current user's rating for this recipe
        rating = RecipeRating.query.filter_by(recipe_id=recipe_id, user_id=current_user.id).first()
        user_rating = rating.rating if rating else None
        
        # Pass the recipe data to the template for pre-filling the form
        return render_template('update_recipe.html', recipe=recipe, rating=user_rating)
    
    if request.method == 'POST':
        recipe_id = request.form.get('recipe_id')
        if not recipe_id:
            return jsonify({"message": "Recipe ID is required."}), 400
        
        recipe = Recipe.query.get(recipe_id)
        if not recipe or recipe.user_id != current_user.id:
            return jsonify({"message": "Recipe not found or access denied."}), 404
        
        # Retrieve data from form
        recipe_name = request.form.get('name')
        ingredients = request.form.get('ingredients')
        instructions = request.form.get('instructions')
        prep_time = request.form.get('prep_time')
        category_name = request.form.get('category')
        new_rating = request.form.get('rating')

        # Update category if provided
        if category_name:
            category = RecipeCategory.query.filter_by(name=category_name).first()
            if not category:
                return jsonify({"message": "Category does not exists"}), 404
            recipe.category_id = category.id

        # Update other attributes
        recipe.name = recipe_name
        recipe.ingredients = ingredients
        recipe.instructions = instructions
        recipe.prep_time = prep_time

        # Fetch current user's rating for this recipe
        rating = RecipeRating.query.filter_by(recipe_id=recipe_id, user_id=current_user.id).first()

        # Update or create current user's rating
        if new_rating:
            if rating:
                rating.rating = new_rating
            else:
                new_user_rating = RecipeRating(
                    recipe_id=recipe.id,
                    user_id=current_user.id,
                    rating=new_rating
                )
                db.session.add(new_user_rating)

        db.session.commit()

        recipe_updated_message = f"Recipe '{recipe.name}' has been successfully updated!"
        return render_template('update_recipe.html', recipe_updated_message=recipe_updated_message, recipe=recipe, rating=new_rating)


@recipe_mgmt_api.route('/delete-recipe/', methods=['GET'])
@token_required
def delete_recipe(current_user):
    # Get recipe_id from query parameters
    recipe_id = request.args.get('recipe_id')

    # Retrieve the username directly from current_user (provided by @token_required)
    username = current_user.username

    # If recipe_id is provided
    if recipe_id:
        try:
            recipe_id = int(recipe_id)    # Convert to integer
        except ValueError:
            delete_error_msg="Invalid recipe ID."
            return render_template('dashboard.html', delete_error_msg=delete_error_msg, username=username)

    # Fetch the recipe
    recipe = Recipe.query.get(recipe_id)

    # Check if the recipe exists and if the logged-in user is the creator
    if not recipe:
        delete_error_msg="Recipe not found."
        return render_template('dashboard.html', delete_error_msg=delete_error_msg, username=username)
    if recipe.user_id != current_user.id:
        delete_error_msg="Access denied. Only the creators can delete their recipes."
        return render_template('dashboard.html', delete_error_msg=delete_error_msg, username=username)
    
    return render_template('confirm_delete.html', recipe=recipe, username=username)


@recipe_mgmt_api.route('/confirm-delete-recipe/', methods=['POST'])
@token_required
def confirm_delete_recipe(current_user):
    # Get recipe_id from query parameters
    recipe_id = request.form.get('recipe_id')

    # Retrieve the username directly from current_user (provided by @token_required)
    username = current_user.username

    # Fetch the recipe
    recipe = Recipe.query.get(recipe_id)

    # Delete the recipe
    db.session.delete(recipe)
    db.session.commit()

    delete_success_msg="Recipe successfully deleted!"
    return render_template('dashboard.html', delete_success_msg=delete_success_msg, username=username)


@recipe_mgmt_api.route('/browse-recipes', methods=['GET'])
def browse_recipes():
    return render_template('browse_recipe.html')


@recipe_mgmt_api.route('/show-all-recipes', methods=['GET'])
def show_all_recipes():
    recipes = Recipe.query.all()

    recipe_list = [
        {
        "id" : recipe.id,
        "name" : recipe.name,
        "category" : recipe.category.name,
        "ingredients" : recipe.ingredients,
        "preparation time" : minutes_to_hours(recipe.prep_time),
        "instructions" : recipe.instructions    
        } 
        for recipe in recipes
    ]
    if not recipe_list:
        no_recipes_message="No recipes available to display."
        return render_template('browse_recipe.html', no_recipes_message=no_recipes_message)
    
    #return jsonify({"recipes" : recipe_list}), 200
    return render_template('browse_recipe.html', recipe_list=recipe_list)


@recipe_mgmt_api.route('/search-recipe/', methods=['GET'])
@token_required
def search_recipe(current_user):
    # Get recipe_id from query parameters
    recipe_id = request.args.get('recipe_id')

    # If recipe_id is provided
    if recipe_id:
        try:
            recipe_id = int(recipe_id)    # Convert to integer
        except ValueError:
            return jsonify({"Error": "Invalid recipe ID"}), 400
    
    # Fetch the recipe from the database
    recipe = Recipe.query.get(recipe_id)
    if not recipe:
        not_found_message="Recipe not found. Please enter again."
        return render_template('browse_recipe.html', not_found_message=not_found_message)

    # Prepare response data
    response = {
        "id" : recipe.id,
        "name" : recipe.name,
        "category" : recipe.category.name,
        "ingredients" : recipe.ingredients,
        "preparation time" : minutes_to_hours(recipe.prep_time),
        "instructions" : recipe.instructions
    }

    rating = RecipeRating.query.filter_by(recipe_id=response['id'], user_id=current_user.id).first()

    # Render the browse-recipes page with the recipe data passed as a context variable
    return render_template('browse_recipe.html', recipe_detail=response, rating=rating)


# Rating Section
@recipe_mgmt_api.route('/add-rating/', methods=['POST'])
@token_required
def add_rating(current_user):
    # Get the recipe id and rating from the user input
    recipe_id = request.form.get("recipe_id", None)
    rating = request.form.get("rating", None)

    # Validate the rating
    if not rating:
        return jsonify({"message": "Must enter a rating."}), 400
    try:
        if not (0 <= int(rating) <= 5):
            return jsonify({"message": "Rating must be between 0 and 5."}), 400
    except ValueError:
        return jsonify({"message": "Rating must be an integer."}), 400

    # Check if the recipe exists
    recipe = Recipe.query.get(recipe_id)
    if not recipe:
        return jsonify({"message": "Recipe not found."}), 404

    # Check if the user has already rated the recipe
    existing_rating = RecipeRating.query.filter_by(recipe_id=recipe_id, user_id=current_user.id).first()
    if existing_rating:
        return jsonify({"message": "You have already rated this recipe. Please update your rating instead."}), 400

    # Add the rating
    new_rating = RecipeRating(recipe_id=recipe_id, user_id=current_user.id, rating=rating)
    db.session.add(new_rating)
    db.session.commit()

    return jsonify({
        "message": "Rating added successfully!",
        "recipe_id": recipe_id,
        "rating": rating
    }), 201


@recipe_mgmt_api.route('/update-rating/', methods=['POST'])
@token_required
def update_rating(current_user):
    # Get the recipe id and rating from the user input
    rating_id = request.form.get("rating_id", None)
    new_rating = request.form.get("rating", None)
    recipe_id = request.form.get("recipe_id", None)
    
    # Validate the rating
    if not new_rating:
        return jsonify({"message": "Enter a new rating."}), 400
    try:
        if not (0 <= int(new_rating) <= 5):
            return jsonify({"message": "Rating must be between 0 and 5."}), 400
    except ValueError:
        return jsonify({"message": "Invalid rating. Must be between 0 and 5"}), 400

    # Check if the rating exists in database
    rating = RecipeRating.query.get(rating_id)
    if not rating:
        return jsonify({"message": "Rating not found."}), 404

    if rating:
        # Update existing rating
        rating.rating = new_rating
        message = "Rating updated successfully!"
    else:
        # Add a new rating entry
        rating = RecipeRating(recipe_id=recipe_id, user_id=current_user.id, rating=new_rating)
        db.session.add(rating)
        message = "Rating added successfully!"

    # Commit the changes
    db.session.commit()

    # Return a success message
    return jsonify({
        "message": message,
        "recipe_id": recipe_id,
        "new_rating": new_rating
    }), 200


@recipe_mgmt_api.route('/delete-rating/', methods=['POST'])
@token_required
def delete_rating(current_user):
    # Get the rating id from form
    rating_id = request.form.get("rating_id", None)
    # Find the rating by ID
    rating = RecipeRating.query.get(rating_id)

    # Check if the rating exists
    if not rating:
        return jsonify({"message": "Rating not found."}), 404

    # Ensure the current user is the owner of the rating
    if rating.user_id != current_user.id:
        return jsonify({"message": "You can only delete your own ratings."}), 403

    # Delete the rating
    db.session.delete(rating)
    db.session.commit()

    return jsonify({"message": "Rating deleted successfully!"}), 200


@recipe_mgmt_api.route('/browse-by-rating', methods=['GET'])
@token_required
def browse_by_rating():
    # Join recipes with their ratings, calculate average rating
    query = db.session.query(
        Recipe,
        db.func.coalesce(db.func.avg(RecipeRating.rating), 0).label("average_rating")
    ).outerjoin(RecipeRating).group_by(Recipe.id).order_by(db.desc("average_rating"))

    recipes = query.all()

    recipes_list = [
        {
            "id": recipe.id,
            "name": recipe.name,
            "category": recipe.category.name,
            "ingredients": recipe.ingredients,
            "prep_time": recipe.prep_time,
            "instructions": recipe.instructions,
            "average_rating": float(average_rating)
        }
        for recipe, average_rating in recipes
    ]

    return jsonify({"recipes": recipes_list}), 200


@recipe_mgmt_api.route('/filter-by-rating', methods=['GET'])
@token_required
def filter_by_rating():
    # Get the minimum rating from user input
    min_rating = float(request.args.get('min_rating', 0))  # Default is 0

    # Query recipes with their average ratings
    query = db.session.query(
        Recipe,
        db.func.coalesce(db.func.avg(RecipeRating.rating), 0).label("average_rating")
    ).outerjoin(RecipeRating).group_by(Recipe.id).having(db.func.coalesce(db.func.avg(RecipeRating.rating), 0) >= min_rating)

    recipes = query.all()

    recipes_list = [
        {
            "id": recipe.id,
            "name": recipe.name,
            "category": recipe.category.name,
            "ingredients": recipe.ingredients,
            "prep_time": recipe.prep_time,
            "instructions": recipe.instructions,
            "average_rating": float(average_rating)
        }
        for recipe, average_rating in recipes
    ]

    return jsonify({"recipes": recipes_list}), 200


# Prep-time Section
@recipe_mgmt_api.route('/filter-by-preptime', methods=['GET'])
@token_required
def filter_by_preptime():
    # Get query from user input
    min_prep_time = request.args.get('min', type=int, default=0)  # Default to 0
    max_prep_time = request.args.get('max', type=int, default=None)  # Default to no upper limit

    # Validate input
    if min_prep_time < 0:
        return jsonify({"message": "Minimum preparation time cannot be negative!"}), 400

    # Query recipes within the specified prep time range
    query = Recipe.query.filter(Recipe.prep_time >= min_prep_time)
    if max_prep_time is not None:
        query = query.filter(Recipe.prep_time <= max_prep_time)

    recipes = query.all()

    recipes_list = [
        {
            "id": recipe.id,
            "name": recipe.name,
            "prep_time": recipe.prep_time,
            "ingredients": recipe.ingredients,
            "instructions": recipe.instructions,
            "category": recipe.category.name,
            "image_url": recipe.image_url,
        }
        for recipe in recipes
    ]

    return jsonify({"recipes": recipes_list}), 200


# Category Section
@recipe_mgmt_api.route('/add-category', methods=['GET', 'POST'])
@token_required
@admin_required
def add_category(current_user):

    username=current_user.username

    if request.method == 'GET':
        cat_add_msg="Enter a new category"
        return render_template('dashboard_admin.html', cat_add_msg=cat_add_msg, username=username)
    
    if request.method == 'POST':
        category_name = request.form.get("category_name", None)
    if category_name == None:
        return jsonify({"message" : "Category name is required!"}), 400
    category = RecipeCategory.query.filter_by(name=category_name).first()
    if category:
        return jsonify({"message": "Category already exists!"}), 400
    new_category = RecipeCategory(name=category_name)
    db.session.add(new_category)
    db.session.commit()

    cat_add_success_msg=f"Category '{category_name}' has been added successfully."
    return render_template('dashboard_admin.html', cat_add_success_msg=cat_add_success_msg, username=username)


@recipe_mgmt_api.route('/delete-category/', methods=['DELETE'])
@token_required
@admin_required
def delete_category(current_user, category_id):
    category = RecipeCategory.query.get(category_id)
    if category:
        db.session.delete(category)
        db.session.commit()
        return jsonify({"message" : "category successfully deleted!"})
    else:
        return jsonify({"message" : "category not found!"}), 404
    

@recipe_mgmt_api.route('/show-all-categories', methods=['GET'])
@token_required
@admin_required
def show_all_categories(current_user):
    categories = RecipeCategory.query.all()
    category_list = [
        {
            "name" : category.name,
            "category id" : category.id
        }
        for category in categories
    ]

    if not category_list:
        no_category_message="No categories available to display."
        return jsonify({"msg": "No categories to display."})
    
    return render_template('dashboard_admin.html', category_list=category_list, username=current_user.username)


@recipe_mgmt_api.route('/filter-by-category/', methods=['GET'])
@token_required
@admin_required
def filter_by_category(current_user):
    # Get the category name from user input
    category_name = request.args.get('category_name', None)

    # Validate input
    if not category_name:
        return jsonify({"message": "Category name is required!"}), 400

    # Find the category in the database
    category = RecipeCategory.query.filter_by(name=category_name).first()
    if not category:
        return jsonify({"message": "Category not found!"}), 404

    # Query recipes for the specified category
    recipes = Recipe.query.filter_by(category_id=category.id).all()

    recipes_list = [
        {
            "id": recipe.id,
            "name": recipe.name,
            "prep_time": recipe.prep_time,
            "ingredients": recipe.ingredients,
            "instructions": recipe.instructions,
            "category": recipe.category.name,
            "image_url": recipe.image_url,
        }
        for recipe in recipes
    ]

    return jsonify({"recipes": recipes_list}), 200


def check_image(url):
    try:
        response = requests.head(url, allow_redirects=True)   
        if response.status_code == 200:
            content_type = response.headers.get('Content-Type')
            if content_type and content_type.startswith('image/'):
                return True
        return False
    except requests.exceptions.RequestException:  
        return False


def minutes_to_hours(minutes):
    hours = minutes // 60
    remaining_minutes = minutes % 60
    if hours < 1:
        return f"{minutes} minutes"
    else:
        return f"{hours} hours and {remaining_minutes} minutes"
