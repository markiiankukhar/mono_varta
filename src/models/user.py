# TODO: 1. create model user

# class User(db.Model)
# id, first name, last name, email, monobank_token
from src.database import db
class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=True)
    last_name = db.Column(db.String(100), nullable=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    mono_token = db.Column(db.String(255), nullable=False)
