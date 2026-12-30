import json

import pytest

from classify import parse_result

GOOD = {"sentiment": "negative", "topic": "late delivery", "needs_reply": True}


def test_good_json_returns_result():
    assert parse_result(json.dumps(GOOD)) == GOOD


def test_broken_json_raises():
    with pytest.raises(ValueError, match="not valid JSON"):
        parse_result('{"sentiment": "negative", "topic":')


def test_missing_key_is_named():
    raw = json.dumps({"sentiment": "negative", "topic": "late delivery"})

    with pytest.raises(ValueError, match="missing needs_reply"):
        parse_result(raw)


def test_wrong_sentiment_raises():
    with pytest.raises(ValueError, match="sentiment"):
        parse_result(json.dumps(GOOD | {"sentiment": "angry"}))
