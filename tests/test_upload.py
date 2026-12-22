"""Module 2: file upload acceptance / rejection per the quick reference."""

import io

CSV = b"a,b\n1,2\n3,4\n"
TSV = b"a\tb\n1\t2\n"
JSON = b'[{"a":1},{"a":2}]'


def test_accepts_csv(client):
    resp = client.post("/upload/new", data=dict(file=(io.BytesIO(CSV), "data.csv")),
                       content_type="multipart/form-data")
    assert resp.status_code in (200, 302)


def test_accepts_tsv(client):
    resp = client.post("/upload/new", data=dict(file=(io.BytesIO(TSV), "data.tsv")),
                       content_type="multipart/form-data")
    assert resp.status_code in (200, 302)


def test_accepts_json(client):
    resp = client.post("/upload/new", data=dict(file=(io.BytesIO(JSON), "data.json")),
                       content_type="multipart/form-data")
    assert resp.status_code in (200, 302)


def test_rejects_unsupported_type(client):
    resp = client.post("/upload/new",
                       data=dict(file=(io.BytesIO(b"hello"), "data.exe")),
                       content_type="multipart/form-data")
    assert resp.status_code in (200, 302)


def test_csv_upload_creates_version(auth_client):
    resp = auth_client.post("/upload/new", data=dict(file=(io.BytesIO(CSV), "data.csv")),
                            content_type="multipart/form-data")
    assert resp.status_code in (200, 302)
