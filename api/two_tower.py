#our own neural network: one tower turns a USER into numbers, the other turns a MOVIE into numbers.
#it learns to make a user's numbers point the same way as the movies they like
import numpy as np
import torch
from torch import nn

from api.recommender import hybrid_scores, movie_lookup, scaled, top_k, user_weights


class TwoTower(nn.Module):
    #text_vectors: the Step 18 embeddings, one row per movie
    def __init__(self, text_vectors, size=64, dropout=0.5):
        super().__init__()
        n_movies, text_size = text_vectors.shape
        self.register_buffer('text_vectors', torch.as_tensor(text_vectors, dtype=torch.float32))

        #movie tower: numbers learned for this movie + numbers made from its text
        self.movie_numbers = nn.Embedding(n_movies, size)
        self.text_layer = nn.Linear(text_size, size)
        self.movie_bonus = nn.Parameter(torch.zeros(n_movies))   #lets popular movies score higher for everyone

        #user tower: a user is described by the movies they rated, so new users work without retraining
        self.rated_numbers = nn.Embedding(n_movies, size)
        self.user_layers = nn.Sequential(
            nn.Dropout(dropout), nn.Linear(size * 2, size * 2), nn.Tanh(),
            nn.Dropout(dropout), nn.Linear(size * 2, size),
        )
        nn.init.normal_(self.movie_numbers.weight, std=0.05)
        nn.init.normal_(self.rated_numbers.weight, std=0.05)

    def movie_tower(self):
        return self.movie_numbers.weight + self.text_layer(self.text_vectors)

    def mix(self, weights):
        length = weights.pow(2).sum(1, keepdim=True).sqrt().clamp(min=1)
        return weights @ self.rated_numbers.weight / length

    def user_tower(self, weights):
        liked = self.mix(weights.clamp(min=0))
        disliked = self.mix((-weights).clamp(min=0))
        return self.user_layers(torch.cat([liked, disliked], dim=1))

    #weights: one row per user, stars - 3 for rated movies and 0 for the rest. returns a score for every movie
    def forward(self, weights):
        return self.user_tower(weights) @ self.movie_tower().T + self.movie_bonus


#ratings table -> two grids (users x movies): the weights, and which movies were rated
def rating_grids(positions, ratings):
    ratings = ratings[ratings['movie_id'].isin(positions)]
    user_rows = {user_id: row for row, user_id in enumerate(ratings['user_id'].unique())}
    rows, columns = ratings['user_id'].map(user_rows), ratings['movie_id'].map(positions)
    weights = np.zeros((len(user_rows), len(positions)), dtype='float32')
    rated = np.zeros_like(weights, dtype=bool)
    weights[rows, columns] = ratings['stars'] - 3
    rated[rows, columns] = True
    return torch.from_numpy(weights), torch.from_numpy(rated)


#each round: hide a random part of every user's ratings, guess the hidden likes, fix the numbers a little
def train_two_tower(movies, ratings, text_vectors, rounds=100, size=64, seed=42):
    torch.manual_seed(seed)
    lookup = movie_lookup(movies)
    weights, rated = rating_grids(lookup['positions'], ratings)
    network = TwoTower(text_vectors, size)
    optimizer = torch.optim.AdamW(network.parameters(), lr=0.003, weight_decay=0.1)

    network.train()
    for _ in range(rounds):
        for batch in torch.randperm(len(weights)).split(64):
            x, x_rated = weights[batch], rated[batch]
            share_shown = torch.rand(len(x), 1) * 0.8 + 0.1
            shown = torch.rand_like(x) < share_shown
            hidden_likes = (x > 0) & ~shown

            scores = network(x * shown).masked_fill(x_rated & shown, -1e9)   #never guess a movie it was shown
            loss = -(scores.log_softmax(dim=1) * hidden_likes).sum() / hidden_likes.sum().clamp(min=1)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

    network.eval()
    return {**lookup, 'network': network}


#the network's chance that each movie is the next one this user likes. rated movies get 0
def network_chances(model, weights, rated):
    with torch.no_grad():
        scores = model['network'](torch.tensor(weights, dtype=torch.float32).unsqueeze(0))[0]
        scores[rated] = -1e9
        return scores.softmax(dim=0).double().numpy()


#personal picks from the network, in the same format as recommend_for_user
def recommend_two_tower(model, stars_by_movie, k):
    weights, rated = user_weights(model, stars_by_movie)
    if not (weights > 0).any():
        return []   #no likes yet, so nothing to go on
    return top_k(model, network_chances(model, weights, rated), rated, k)


#half hybrid + half network. the square root stops one very confident guess from drowning out the rest
def recommend_combined(content_index, cf_index, model, stars_by_movie, k, network_share=0.5):
    weights, rated = user_weights(content_index, stars_by_movie)
    if not (weights > 0).any():
        return []
    hybrid = hybrid_scores(content_index, cf_index, weights)
    hybrid[rated] = 0
    network = np.sqrt(network_chances(model, weights, rated))
    mixed = (1 - network_share) * scaled(hybrid) + network_share * scaled(network)
    return top_k(content_index, mixed, rated, k)
