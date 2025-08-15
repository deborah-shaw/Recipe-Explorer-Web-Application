from app import create_app, db
from flask import Flask, render_template, redirect, url_for

app = create_app()

#initializing database
with app.app_context():
    db.create_all()

@app.route('/')
def index():
    return redirect(url_for('user_authen_api.index'))

print(app.jinja_loader.searchpath)

if __name__ == "__main__":
    app.run(debug=True)