import logging
from app.core.logging import SecretRedactionFilter


def test_nested_secret_values_are_redacted():
    record = logging.LogRecord("test", logging.INFO, "", 0, "%s", ({"api_key": "secret", "nested": ["token=abc"]},), None)
    SecretRedactionFilter().filter(record)
    assert "secret" not in str(record.args)
    assert "abc" not in str(record.args)
