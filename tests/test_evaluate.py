import pandas as pd

from scripts.evaluate import evaluate, popularity_model, split_ratings

#user 1 is hiding movie 30 (liked) and movie 40 (not liked). user 2 is hiding movie 30 (liked)
TRAIN = pd.DataFrame({
    'user_id':  [1, 1, 2, 2, 3],
    'movie_id': [10, 20, 10, 50, 50],
    'stars':    [5, 4, 5, 5, 5],
})
TEST = pd.DataFrame({
    'user_id':  [1, 1, 2],
    'movie_id': [30, 40, 30],
    'stars':    [5, 2, 4],
})


def test_split_hides_about_20_percent_of_each_user():
    ratings = pd.DataFrame({'user_id': [1] * 10 + [2] * 5, 'movie_id': range(15), 'stars': 5})
    train, test = split_ratings(ratings)
    assert list(test.groupby('user_id').size()) == [2, 1]
    assert len(train) + len(test) == 15
    assert set(train.index) & set(test.index) == set()


def test_perfect_model():
    score = evaluate(lambda seen, k: [30], TRAIN, TEST)
    assert score == {'users': 2, 'hit_rate': 1.0, 'precision': 0.1, 'recall': 1.0}


def test_useless_model():
    score = evaluate(lambda seen, k: [99], TRAIN, TEST)
    assert score == {'users': 2, 'hit_rate': 0.0, 'precision': 0.0, 'recall': 0.0}


def test_disliked_hidden_movie_does_not_count():
    score = evaluate(lambda seen, k: [40], TRAIN, TEST)
    assert score['hit_rate'] == 0.0


def test_popularity_skips_movies_already_seen():
    recommend_fn = popularity_model(TRAIN)
    assert recommend_fn({}, 3) == [10, 50, 20]
    assert recommend_fn({10: 5}, 3) == [50, 20]
