"""Regression checks for temporal train/eval day scoping."""
import polars as pl
import pytest

from src.evaluation.split import restrict_eval_days, time_split


def test_scope_preserves_training_and_rejects_missing_days():
    matrix = pl.DataFrame({'day': [1, 2, 3, 4, 5]})
    train, evaluation, info = time_split(matrix, split_day=2)
    scoped, updated = restrict_eval_days(evaluation, info, [4, 5])
    assert train['day'].to_list() == [1, 2]
    assert scoped['day'].to_list() == [4, 5]
    assert updated.n_train == info.n_train and updated.n_eval == 2
    for days in ([], [2], [6]):
        with pytest.raises(ValueError):
            restrict_eval_days(evaluation, info, days)
