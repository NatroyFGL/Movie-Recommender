"""Make an existing user an admin, so they can add, edit and delete movies:

    python -m scripts.make_admin quang

Sign up first (POST /users), then run this. In Docker:  docker compose exec api python -m scripts.make_admin quang
"""
import sys

from sqlmodel import Session, select

from api.database import User, create_tables, engine


def make_admin(username, db_engine=engine):
    create_tables(db_engine)
    with Session(db_engine) as session:
        user = session.exec(select(User).where(User.username == username)).first()
        if user is None:
            raise SystemExit(f'No user called {username}. Sign up first with POST /users')
        user.is_admin = True
        session.add(user)
        session.commit()
    print(f'{username} is now an admin')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python -m scripts.make_admin USERNAME')
    make_admin(sys.argv[1])
