from concurrent.futures import ThreadPoolExecutor

import pytest

import app as web


@pytest.fixture
def transfer(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "OUT_DIR", str(tmp_path))
    with web.app.test_client() as client:
        response = client.post("/api/generate", json={"width": 6, "depth": 5, "height": 4})
        url = response.json["files"]["schem"]
        return url, client.get(url).data


def request(path, payload):
    with web.app.test_client() as client:
        return client.post(path, json=payload)


def test_transfer_is_single_use_even_when_redeemed_concurrently(transfer):
    url, data = transfer
    issued = request("/api/transfer", {"file": url})
    assert issued.status_code == 201
    code = issued.json["code"]
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(
            lambda _: request("/api/transfer/redeem", {"code": code}), range(2)
        ))
    assert sorted(result.status_code for result in responses) == [200, 404]
    assert next(result.data for result in responses if result.status_code == 200) == data


def test_expired_code_and_invalid_file(transfer, monkeypatch):
    url, _ = transfer
    assert request("/api/transfer", {"file": "/files/../secret.schem"}).status_code == 404
    monkeypatch.setattr(web, "TRANSFER_TTL", 0)
    code = request("/api/transfer", {"file": url}).json["code"]
    assert request("/api/transfer/redeem", {"code": code}).status_code == 404
