import csv
import gzip
import pickle
from pathlib import Path

from sqlmodel import Session, SQLModel, delete, select
from api.database import Movie, Rating, engine

PKL_FILE = Path('model/movie_list.pkl')         #made by the notebook (your laptop)
SEED_FILE = Path('seed/movies.csv.gz')          #in the repo (servers like Render)


#[(movie_id, title, tags), ...] from the notebook's file if it exists, otherwise from the repo's seed file
def load_movies():
    if PKL_FILE.exists():
        movies = pickle.load(open(PKL_FILE, 'rb'))
        return [(int(row.movie_id), row.title, row.tags) for row in movies.itertuples()]
    with gzip.open(SEED_FILE, 'rt', encoding='utf-8', newline='') as file:
        return [(int(row['movie_id']), row['title'], row['tags']) for row in csv.DictReader(file)]


def seed(db_engine=engine):
    SQLModel.metadata.create_all(db_engine)
    movies = load_movies()
    #delete then refill. ratings go first: Postgres won't delete a movie that still has ratings
    with Session(db_engine) as session:
        session.exec(delete(Rating))
        session.exec(delete(Movie))
        for movie_id, title, tags in movies:
            session.add(Movie(movie_id=movie_id, title=title, tags=tags))
        session.commit()

        count = len(session.exec(select(Movie)).all())
    print('Seeded', count, 'movies')


if __name__ == '__main__':
    seed()
