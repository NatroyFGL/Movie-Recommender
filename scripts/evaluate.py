from importlib.util import find_spec

import mlflow
import numpy as np
import pandas as pd
from sqlmodel import Session, select

from api.database import Movie, Rating, engine
from api.embeddings import build_embedding_index
from api.recommender import build_cf_index, build_index, recommend_for_user, recommend_hybrid

K = 10
LIKED = 4   #4-5 stars counts as "liked"

#MLflow saves every run into this small database file
TRACKING_URI = 'sqlite:///mlflow.db'
EXPERIMENT = 'movie-recommender'


#all movies + all ratings from the database
def load_data(db_engine=engine):
    with Session(db_engine) as session:
        movies = session.exec(select(Movie).order_by(Movie.id)).all()
        ratings = session.exec(select(Rating)).all()
    ratings = pd.DataFrame([{'user_id': r.user_id, 'movie_id': r.movie_id, 'stars': r.stars} for r in ratings])
    return movies, ratings


#hide 20% of every user's ratings. models only see train, then we check them against test
def split_ratings(ratings, test_size=0.2, seed=42):
    test = ratings.groupby('user_id').sample(frac=test_size, random_state=seed)
    train = ratings.drop(test.index)
    return train, test


#give one model the exam: for each user, recommend k movies from their train ratings,
#then count how many of their hidden liked movies it found
def evaluate(recommend_fn, train, test, k=K):
    train_by_user = {user_id: dict(zip(group['movie_id'], group['stars'])) for user_id, group in train.groupby('user_id')}
    hidden_likes = test[test['stars'] >= LIKED].groupby('user_id')['movie_id'].apply(set)

    hits, precisions, recalls = [], [], []
    for user_id, hidden in hidden_likes.items():
        seen = train_by_user.get(user_id, {})
        found = len(set(recommend_fn(seen, k)) & hidden)
        hits.append(found > 0)
        precisions.append(found / k)
        recalls.append(found / len(hidden))

    return {
        'users': len(hits),
        'hit_rate': round(float(np.mean(hits)), 3),
        'precision': round(float(np.mean(precisions)), 3),
        'recall': round(float(np.mean(recalls)), 3),
    }


#each model below returns a recommend_fn(seen, k) -> list of movie_ids

#baseline 1: random movies
def random_model(movies, seed=42):
    rng = np.random.default_rng(seed)
    movie_ids = [movie.movie_id for movie in movies]

    def recommend_fn(seen, k):
        picks = rng.choice(movie_ids, size=k + len(seen), replace=False)
        return [int(movie_id) for movie_id in picks if movie_id not in seen][:k]
    return recommend_fn


#baseline 2: the most liked movies in train, the same list for everyone
def popularity_model(train):
    most_liked = list(train[train['stars'] >= LIKED]['movie_id'].value_counts().index)

    def recommend_fn(seen, k):
        return [movie_id for movie_id in most_liked if movie_id not in seen][:k]
    return recommend_fn


#our recommender from api/recommender.py
def content_model(movies, method='tfidf'):
    index = build_index(movies, method)

    def recommend_fn(seen, k):
        return [movie['movie_id'] for movie in recommend_for_user(index, seen, k)]
    return recommend_fn


#content again, but a neural network turns the tags into numbers that capture meaning
def embedding_model(movies):
    index = build_embedding_index(movies)

    def recommend_fn(seen, k):
        return [movie['movie_id'] for movie in recommend_for_user(index, seen, k)]
    return recommend_fn


#collaborative filtering, learned from train ONLY (it must never see the hidden test ratings)
def cf_model(movies, train, n_factors=50):
    index = build_cf_index(movies, train, n_factors)

    def recommend_fn(seen, k):
        return [movie['movie_id'] for movie in recommend_for_user(index, seen, k)]
    return recommend_fn


#hybrid: collaborative + content (what the API's /for-you uses, with cf_share=0.8)
def hybrid_model(movies, train, n_factors=50, cf_share=0.8):
    content_index = build_index(movies)
    cf_index = build_cf_index(movies, train, n_factors)

    def recommend_fn(seen, k):
        return [movie['movie_id'] for movie in recommend_hybrid(content_index, cf_index, seen, k, cf_share)]
    return recommend_fn


#our own neural network, alone and mixed 50/50 with the hybrid. trained on train ONLY
def two_tower_models(movies, train):
    from api.two_tower import recommend_combined, recommend_two_tower, train_two_tower

    content_index = build_index(movies)
    cf_index = build_cf_index(movies, train)
    text_vectors = build_embedding_index(movies)['vectors']
    text_vectors = text_vectors / np.linalg.norm(text_vectors, axis=1, keepdims=True)
    model = train_two_tower(movies, train, text_vectors)

    def network_fn(seen, k):
        return [movie['movie_id'] for movie in recommend_two_tower(model, seen, k)]

    def combined_fn(seen, k):
        return [movie['movie_id'] for movie in recommend_combined(content_index, cf_index, model, seen, k)]
    return network_fn, combined_fn


#cold start exam: pretend every user is new and has only told us 3 movies they like
def new_user_train(train, likes=3):
    return train[train['stars'] >= LIKED].groupby('user_id').head(likes)


#save one result to MLflow: the settings used (params) and the scores (metrics)
def log_run(run_name, params, score):
    with mlflow.start_run(run_name=run_name):
        mlflow.log_params(params)
        mlflow.log_metrics({
            'hit_rate_at_10': score['hit_rate'],
            'precision_at_10': score['precision'],
            'recall_at_10': score['recall'],
        })


def start_mlflow():
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)


def main():
    start_mlflow()
    movies, ratings = load_data()
    train, test = split_ratings(ratings)
    print(f'{len(ratings)} ratings -> {len(train)} train, {len(test)} hidden test\n')

    #name: (settings to record, model)
    models = {
        'random': ({}, random_model(movies)),
        'popularity': ({}, popularity_model(train)),
        'content (word counts)': ({'method': 'counts'}, content_model(movies, 'counts')),
        'content (tf-idf)': ({'method': 'tfidf'}, content_model(movies, 'tfidf')),
        'collaborative (svd)': ({'n_factors': 50}, cf_model(movies, train)),
        'hybrid (80/20)': ({'n_factors': 50, 'cf_share': 0.8}, hybrid_model(movies, train)),
    }
    if find_spec('sentence_transformers'):
        models['content (embeddings)'] = ({'method': 'all-MiniLM-L6-v2'}, embedding_model(movies))
        print('Training the two-tower network (about 20 seconds)...\n')
        network_fn, combined_fn = two_tower_models(movies, train)
        models['two-tower (pytorch)'] = ({'size': 64, 'rounds': 100}, network_fn)
        models['hybrid + two-tower'] = ({'size': 64, 'rounds': 100, 'network_share': 0.5}, combined_fn)
    else:
        print('Skipping the neural networks. To include them: pip install -r requirements-ml.txt\n')

    exams = {
        'ALL USERS': train,
        'NEW USERS (only 3 likes each)': new_user_train(train),
    }
    for exam_name, exam_train in exams.items():
        print(exam_name)
        print(f"{'model':<24}{'hit_rate@10':>13}{'precision@10':>14}{'recall@10':>11}")
        for name, (params, recommend_fn) in models.items():
            score = evaluate(recommend_fn, exam_train, test)
            print(f"{name:<24}{score['hit_rate']:>13}{score['precision']:>14}{score['recall']:>11}")
            log_run(name, {'model': name, 'exam': exam_name, 'k': K, 'seed': 42, **params}, score)
        print(f"(scored on {score['users']} users)\n")
    print(f'Logged to MLflow. See the dashboard with:  mlflow ui --backend-store-uri {TRACKING_URI}')


if __name__ == '__main__':
    main()
