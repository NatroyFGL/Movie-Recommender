"""Save the movie list (id, title, tags) as seed/movies.csv.gz, so a fresh server can fill its database
without the Kaggle files or the notebook. Run it again after rebuilding model/movie_list.pkl:

    python -m scripts.export_seed
"""
import csv
import gzip
import pickle
from pathlib import Path

SEED_FILE = Path('seed/movies.csv.gz')


def main():
    movies = pickle.load(open('model/movie_list.pkl', 'rb'))
    SEED_FILE.parent.mkdir(exist_ok=True)
    with gzip.open(SEED_FILE, 'wt', encoding='utf-8', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['movie_id', 'title', 'tags'])
        for row in movies.itertuples():
            writer.writerow([int(row.movie_id), row.title, row.tags])
    print(f'wrote {SEED_FILE} ({len(movies)} movies, {SEED_FILE.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    main()
