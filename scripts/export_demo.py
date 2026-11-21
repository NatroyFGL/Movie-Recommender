"""Export the recommender for the static web demo in demo/.

It builds the same index the API builds (api/recommender.py) from the movies in the
database and writes small JSON files that demo/recommender.js uses in the browser:

  demo/data/movies.json     one row per movie: [movie_id, title, year, genres, rating, votes]
  demo/data/overviews.json  plot summaries, same order as movies.json
  demo/data/vectors.json    each movie's word counts, same order as movies.json
  demo/data/vocab.json      the 5,000 words the counts refer to
  demo/data/eval.json       hit rate / precision / recall from scripts/evaluate.py

Run it from the project folder after seeding the database:

    python -m scripts.export_demo
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.preprocessing import normalize
from sqlmodel import Session, select

from api.database import Movie, engine
from api.recommender import build_index
from scripts import evaluate

OUT = Path('demo/data')
TMDB_CSV = Path('data/tmdb_5000_movies.csv')


#one record per line keeps the files readable and the git diffs small
def write_json(name, records):
    path = OUT / name
    lines = ',\n'.join(json.dumps(record, ensure_ascii=False, separators=(',', ':')) for record in records)
    path.write_text(f'[\n{lines}\n]\n', encoding='utf-8')
    print(f'wrote {path} ({path.stat().st_size / 1024:,.0f} KB)')


#year, genres, rating and plot from the Kaggle TMDB file (optional: the demo works without them)
def load_details():
    if not TMDB_CSV.exists():
        print(f'{TMDB_CSV} not found, exporting without years, genres and plots')
        return {}
    df = pd.read_csv(TMDB_CSV)
    details = {}
    for row in df.itertuples():
        year = int(row.release_date[:4]) if isinstance(row.release_date, str) else None
        genres = [genre['name'] for genre in json.loads(row.genres)]
        overview = row.overview if isinstance(row.overview, str) else ''
        details[int(row.id)] = (year, genres, float(row.vote_average), int(row.vote_count), overview)
    return details


#word counts for one movie as "gap*count" tokens, e.g. "12,5*2,33".
#gap = distance to the previous word's column, "*count" is left out when the count is 1
def encode_row(matrix, row):
    start, end = matrix.indptr[row], matrix.indptr[row + 1]
    tokens, previous = [], 0
    for column, count in zip(matrix.indices[start:end], matrix.data[start:end]):
        gap = int(column) - previous
        previous = int(column)
        tokens.append(str(gap) if count == 1 else f'{gap}*{int(count)}')
    return ','.join(tokens)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with Session(engine) as session:
        movies = session.exec(select(Movie).order_by(Movie.id)).all()

    #the exact index the API serves, plus the raw counts and the words behind it
    index = build_index(movies)
    vectorizer = CountVectorizer(max_features=5000, stop_words='english')
    counts = vectorizer.fit_transform([movie.tags for movie in movies])
    counts.sort_indices()
    difference = abs(normalize(counts.astype(float)) - index['vectors'])
    assert difference.max() < 1e-12, 'exported counts do not match api/recommender.py'

    details = load_details()
    rows, overviews = [], []
    for movie in movies:
        year, genres, rating, votes, overview = details.get(movie.movie_id, (None, [], None, 0, ''))
        rows.append([movie.movie_id, movie.title, year, genres, rating, votes])
        overviews.append(overview)

    write_json('movies.json', rows)
    write_json('overviews.json', overviews)
    write_json('vectors.json', [encode_row(counts, row) for row in range(counts.shape[0])])
    write_json('vocab.json', [str(word) for word in vectorizer.get_feature_names_out()])

    #same exam as scripts/evaluate.py
    all_movies, ratings = evaluate.load_data()
    train, test = evaluate.split_ratings(ratings)
    models = {
        'Random': evaluate.random_model(all_movies),
        'Most popular': evaluate.popularity_model(train),
        'This model (word counts)': evaluate.content_model(all_movies),
    }
    results = []
    for name, recommend_fn in models.items():
        score = evaluate.evaluate(recommend_fn, train, test)
        results.append({'model': name, **score})
        print(f"{name:<26} hit_rate@10={score['hit_rate']}  precision@10={score['precision']}  recall@10={score['recall']}")

    summary = {
        'k': evaluate.K,
        'liked_stars': evaluate.LIKED,
        'ratings': len(ratings),
        'train': len(train),
        'test': len(test),
        'users': results[0]['users'],
        'movies': len(movies),
        'nonzero_counts': int(counts.nnz),
        'results': results,
    }
    path = OUT / 'eval.json'
    path.write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f'wrote {path}')
    print(f'{len(movies)} movies, {counts.shape[1]} words, {np.mean(np.diff(counts.indptr)):.0f} words per movie on average')


if __name__ == '__main__':
    main()
