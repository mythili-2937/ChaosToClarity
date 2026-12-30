from io import BytesIO

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app

BASE = "/api/v1/documents/"


def pdf(blank=False, locked=False):
    with pymupdf.open() as doc:
        page = doc.new_page()
        if not blank:
            page.insert_text((50, 70), "Scholarship")
        doc.new_page()
        if locked:
            return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                               owner_pw="owner", user_pw="test")
        return doc.tobytes()


def word():
    doc = Document()
    doc.add_paragraph("Eligibility")
    doc.add_paragraph("")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "Income"
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(APP_ENV="test", UPLOAD_DIR=tmp_path, MAX_UPLOAD_SIZE_MB=1))) as c:
        yield c


def post(client, name, data):
    return client.post(BASE + "upload", files={"file": (name, data)})


@pytest.mark.parametrize("name,make", [("notice.PDF", pdf), ("notice.docx", word)])
def test_roundtrip(client, name, make):
    data = make()
    res = post(client, name, data)
    assert res.status_code == 200
    info = res.json()
    key = info["document_id"]
    sources = client.app.state.documents.records[key].sources
    if make is pdf:
        assert info["page_count"] == 2 and info["warnings"]
        assert sources[0].page_number == 1 and sources[0].text == "Scholarship"
        assert info["character_count"] == 11
    else:
        assert info["page_count"] is None
        assert sources[2].paragraph_number == 3 and sources[2].text == "Income"
        assert info["character_count"] == 17
    path = BASE + key
    other = TestClient(client.app)
    assert other.get(path + "/preview").status_code == 403
    assert other.delete(path).status_code == 403
    assert client.get(path + "/preview").content == data
    assert client.delete(path).status_code == 200
    assert client.get(path + "/preview").status_code == 404


def test_expiry(client):
    key = post(client, "test.pdf", pdf()).json()["document_id"]
    store = client.app.state.documents
    store.records[key].expires = 0
    assert client.get(BASE + key + "/preview").status_code == 404
    assert not store.records


@pytest.mark.parametrize("name,data,status", [
    ("a.txt", b"text", 415), ("a.pdf", b"", 400), ("bad.pdf", b"%PDF-x", 400),
    ("fake.pdf", word(), 415), ("fake.docx", pdf(), 415), ("../a.pdf", pdf(), 400),
    ("locked.pdf", pdf(locked=True), 400), ("empty.pdf", pdf(blank=True), 400),
    ("huge.pdf", b"x" * (1024**2 + 1), 413), ("huge.pdf", b"x" * (2**21), 413)
], ids=[f"invalid-{i}" for i in range(10)])
def test_rejected(client, name, data, status):
    res = post(client, name, data)
    assert res.status_code == status
    assert res.json()["error"]["details"] is None
    assert not client.app.state.documents.records


@pytest.mark.parametrize("name,make,kind,total", [
    ("notice.pdf", pdf, "page", 2), ("notice.docx", word, "paragraph", 3)])
def test_source_preview(client, name, make, kind, total):
    key = post(client, name, make()).json()["document_id"]
    url = BASE + key + "/preview?source="
    result = client.get(url + "1")
    assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
    assert result.json()["text"].strip() in ("Scholarship", "Eligibility")
    assert result.json()["total"] == total and result.json()["kind"] == kind
    assert TestClient(client.app).get(url + "1").status_code == 403
    assert client.get(url + "0").status_code == 422
    assert client.get(url + str(total + 1)).status_code == 404
    client.delete(BASE + key)
    assert client.get(url + "1").status_code == 404
