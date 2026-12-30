import pytest
import responses

import sync

URL = "https://api.example.com/comments"
KEY = "test-key"


@pytest.fixture
def sleeps(monkeypatch):
    """Replace time.sleep and record the requested waits."""
    waits = []
    monkeypatch.setattr(sync.time, "sleep", waits.append)
    return waits


@responses.activate
def test_200_returns_json_and_sends_key(sleeps):
    payload = {"comments": [{"id": 1}]}
    responses.get(URL, json=payload)

    assert sync.fetch(URL, KEY) == payload
    assert len(responses.calls) == 1
    assert responses.calls[0].request.headers["X-API-Key"] == KEY
    assert sleeps == []


@responses.activate
def test_401_raises_auth_error_without_retry(sleeps):
    responses.get(URL, status=401)

    with pytest.raises(sync.AuthError, match="SOURCE_API_KEY"):
        sync.fetch(URL, KEY)
    assert len(responses.calls) == 1
    assert sleeps == []


@responses.activate
def test_404_raises_not_found_with_url_without_retry(sleeps):
    responses.get(URL, status=404)

    with pytest.raises(sync.NotFound) as error:
        sync.fetch(URL, KEY)
    assert URL in str(error.value)
    assert len(responses.calls) == 1
    assert sleeps == []


@responses.activate
def test_429_waits_for_retry_after_then_succeeds(sleeps):
    payload = {"comments": []}
    responses.get(URL, status=429, headers={"Retry-After": "7"})
    responses.get(URL, json=payload)

    assert sync.fetch(URL, KEY) == payload
    assert len(responses.calls) == 2
    assert sleeps == [7]


@responses.activate
def test_500_every_time_raises_after_four_requests(sleeps):
    responses.get(URL, status=500)

    with pytest.raises(sync.ServerError, match="500"):
        sync.fetch(URL, KEY)
    assert len(responses.calls) == 4
    assert sleeps == [2, 4, 8]
