"""User service — business logic for user operations.

Separates DB queries and business rules from routes.
Routes should only: parse request → call service → return response.

Usage:
    from src.services.user_service import UserService

    user = UserService.get_by_id(user_id)
    current = UserService.get_current_user()
"""

from src.models.user import User
from src.database import db
from flask import g

# [user-service]: implement user service methods and use them in routes
class UserService:
    """Handles user-related business logic and DB access."""

    @staticmethod
    def get_by_id(user_id: int) -> User | None:
        """Fetch user by primary key. Returns None if not found.

        Hints:
            - db.session.get(User, user_id) — preferred over User.query.get()
            - Returns None (not 404) — let the caller decide how to handle missing user
        """
        # YOUR CODE HERE
        return db.session.get(User, int(user_id))

    @staticmethod
    def get_by_email(email: str) -> User | None:
        """Fetch user by email. Used during login.

        Hints:
            - User.query.filter_by(email=email).first()
        """
        # YOUR CODE HERE
        return User.query.filter_by(email=email).first()

    @staticmethod
    def get_current_user() -> User:
        """Get the authenticated user from the request context (set by jwt_required).

        Call this inside a route that has @jwt_required.
        Returns the User object stored in g.current_user during token validation.

        Raises AttributeError if called without @jwt_required — that's a bug.
        """
        # return g.current_user
        if not hasattr(g, "current_user") or g.current_user is None:
            raise AttributeError(
                "g.current_user is not set. Did you forget to decorate the route with @jwt_required?"
            )
        return g.current_user

    @staticmethod
    def create(email: str, password: str) -> User:
        """Create a new user with email and hashed password.

        Used by POST /api/auth/register.

        Steps:
            1. Create User instance with email
            2. Call user.set_password(password)
            3. db.session.add(user)
            4. db.session.commit()
            5. Return user

        Hints:
            - first_name/last_name are None until bank token is linked
            - monobank_token is None until bank token is linked
        """
        # YOUR CODE HERE
        user = User(
            email=email,
        )
        user.set_password(password)

        db.session.add(user)
        db.session.commit()
        return user


    @staticmethod
    def email_exists(email: str) -> bool:
        """Check if email is already registered. Used for validation before creating.

        Hints:
            - User.query.filter_by(email=email).first() is not None
        """
        # YOUR CODE HERE
        return User.query.filter_by(email=email).first() is not None
