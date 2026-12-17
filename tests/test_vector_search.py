import numpy as np
import pytest

pytest.importorskip('faiss')
from api.vector_search import build_search_index, search


def make_vectors(rows=500, size=16):
    vectors = np.random.default_rng(0).normal(size=(rows, size))
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def test_finds_itself_first():
    vectors = make_vectors()
    row, score = search(build_search_index(vectors), vectors[7], 3)[0]
    assert row == 7
    assert score == pytest.approx(1.0, abs=1e-5)


def test_exact_search_matches_numpy():
    vectors = make_vectors()
    expected = np.argsort(-(vectors @ vectors[7]))[:10]
    assert [row for row, _ in search(build_search_index(vectors), vectors[7], 10)] == list(expected)


def test_checking_every_shelf_matches_exact():
    vectors = make_vectors()
    exact = search(build_search_index(vectors), vectors[7], 10)
    all_shelves = search(build_search_index(vectors, shelves=8, shelves_to_check=8), vectors[7], 10)
    assert [row for row, _ in all_shelves] == [row for row, _ in exact]


def test_asking_for_too_many_returns_what_exists():
    vectors = make_vectors(rows=3)
    assert len(search(build_search_index(vectors), vectors[0], 10)) == 3
