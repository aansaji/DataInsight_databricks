"""Module 4: local pandas engine parity."""

from datainsight.engines import LocalEngine


def test_local_engine_profile_and_missing():
    import pandas as pd
    eng = LocalEngine()
    df = pd.DataFrame({"a": [1, None, 3], "b": ["x", "y", None]})
    prof = eng.profile(df)
    assert prof["rows"] == 3
    assert prof["missing"]["a"] == 1
    assert prof["missing"]["b"] == 1


def test_local_engine_clean_drop():
    import pandas as pd
    eng = LocalEngine()
    df = pd.DataFrame({"a": [1, None, 3], "b": [4, 5, 6]})
    cleaned, log = eng.clean_missing(df, {"a": {"strategy": "drop", "value": None}})
    assert len(cleaned) == 2
    assert cleaned["a"].isna().sum() == 0


def test_local_engine_clean_mean():
    import pandas as pd
    eng = LocalEngine()
    df = pd.DataFrame({"a": [1.0, None, 3.0]})
    cleaned, log = eng.clean_missing(df, {"a": {"strategy": "mean", "value": None}})
    assert cleaned["a"].isna().sum() == 0
