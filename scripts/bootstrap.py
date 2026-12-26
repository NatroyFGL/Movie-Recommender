"""Fill an empty database when the server starts. Does nothing if the data is already there.

    server starts (Docker / Render)
          |
          v
    no movies?            -> seed_db: 4,800 movies (from model/ or seed/movies.csv.gz)
          |
          v
    no MovieLens users?   -> import_movielens: 610 users + 70,193 ratings (downloaded if data/ is missing)
          |
          v
    start the API

Run by the Dockerfile before uvicorn. You can also run it yourself:  python -m scripts.bootstrap
"""
from sqlmodel import Session, SQLModel, col, select

from api.database import Movie, User, engine
from scripts.import_movielens import PREFIX, import_movielens
from scripts.seed_db import seed


def bootstrap(db_engine=engine):
    SQLModel.metadata.create_all(db_engine)
    with Session(db_engine) as session:
        has_movies = session.exec(select(Movie.id).limit(1)).first() is not None
        has_movielens = session.exec(select(User.id).where(col(User.username).startswith(PREFIX)).limit(1)).first() is not None

    if not has_movies:
        seed(db_engine)
    if not has_movielens:
        import_movielens(db_engine)
    if has_movies and has_movielens:
        print('Database already filled, nothing to do')


if __name__ == '__main__':
    bootstrap()
