import mlflow

from scripts.evaluate import log_run


def test_log_run_saves_settings_and_scores(tmp_path):
    mlflow.set_tracking_uri(f'sqlite:///{tmp_path / "mlflow.db"}')
    mlflow.set_experiment('test-experiment')

    log_run('hybrid test', {'model': 'hybrid', 'cf_share': 0.8}, {'hit_rate': 0.75, 'precision': 0.2, 'recall': 0.22})

    runs = mlflow.search_runs(experiment_names=['test-experiment'])
    assert len(runs) == 1
    run = runs.iloc[0]
    assert run['tags.mlflow.runName'] == 'hybrid test'
    assert run['params.cf_share'] == '0.8'
    assert run['metrics.hit_rate_at_10'] == 0.75
