#try many hybrid settings, log every one to MLflow, and print the best
from scripts.evaluate import (
    evaluate, hybrid_model, load_data, log_run, new_user_train, split_ratings, start_mlflow, K,
)

N_FACTORS = [20, 50, 100]
CF_SHARES = [0.5, 0.7, 0.8, 0.9, 1.0]


def main():
    start_mlflow()
    movies, ratings = load_data()
    train, test = split_ratings(ratings)
    cold_train = new_user_train(train)

    results = []
    print(f"{'n_factors':>9}{'cf_share':>10}{'hit_rate':>10}{'precision':>11}{'new_user_hit':>14}")
    for n_factors in N_FACTORS:
        for cf_share in CF_SHARES:
            recommend_fn = hybrid_model(movies, train, n_factors, cf_share)
            score = evaluate(recommend_fn, train, test)
            cold = evaluate(recommend_fn, cold_train, test)

            params = {'model': 'hybrid', 'exam': 'tuning', 'k': K, 'seed': 42, 'n_factors': n_factors, 'cf_share': cf_share}
            log_run(f'hybrid f={n_factors} cf={cf_share}', params, score)
            results.append((score['hit_rate'], score['precision'], n_factors, cf_share))
            print(f"{n_factors:>9}{cf_share:>10}{score['hit_rate']:>10}{score['precision']:>11}{cold['hit_rate']:>14}")

    hit_rate, precision, n_factors, cf_share = max(results)
    print(f'\nbest: n_factors={n_factors}, cf_share={cf_share} -> hit_rate {hit_rate}, precision {precision}')


if __name__ == '__main__':
    main()
