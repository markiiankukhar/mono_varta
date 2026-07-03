from src.database import db
from src.models.user import User


def get_all_users() -> list[User]:
    return User.query.all()


def get_user_by_id(user_id: int) -> User | None:
    return db.session.get(User, user_id)


def create_user(username: str, email: str) -> User:
    user = User(username=username, email=email)
    db.session.add(user)
    db.session.commit()
    return user


def update_user(user_id: int, **kwargs) -> User | None:
    user = db.session.get(User, user_id)
    if not user:
        return None
    for key, value in kwargs.items():
        if hasattr(user, key):
            setattr(user, key, value)
    db.session.commit()
    return user


def delete_user(user_id: int) -> bool:
    user = db.session.get(User, user_id)
    if not user:
        return False
    db.session.delete(user)
    db.session.commit()
    return True
