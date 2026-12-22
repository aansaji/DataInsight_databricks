"""Module 6: quality score 0-100 before/after cleaning."""

from datainsight.quality import score


def test_score_empty_is_100():
    import pandas as pd
    assert score(pd.DataFrame())["score"] == 100.0


def test_score_no_missing_is_100():
    import pandas as pd
    df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
    assert score(df)["score"] == 100.0


def test_score_reflects_missing():
    import pandas as pd
    df = pd.DataFrame({"a": [1, None, 3], "b": [4, 5, None]})
    s = score(df)["score"]
    assert 0 < s < 100
