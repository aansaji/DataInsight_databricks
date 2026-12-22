"""Module 7: privacy detection (regex + column-name rules)."""

from datainsight.privacy import detect_personal_data, masked_sample


def test_detects_email_and_phone():
    import pandas as pd
    df = pd.DataFrame({
        "email": ["a@b.com", "c@d.com"],
        "phone": ["+1-555-000-1111", "555-000-2222"],
        "amount": [1.0, 2.0],
    })
    findings = detect_personal_data(df)
    assert "email" in findings
    assert any("email" in t for t in findings["email"])
    assert "phone" in findings
    assert "amount" not in findings


def test_masked_sample_hides_values():
    import pandas as pd
    df = pd.DataFrame({"email": ["a@b.com", "c@d.com"]})
    sample = masked_sample(df, "email")
    assert all(s == "***" for s in sample)


def test_column_name_hints():
    import pandas as pd
    df = pd.DataFrame({"ssn": ["123-45-6789", "987-65-4321"]})
    findings = detect_personal_data(df)
    assert "ssn" in findings
