"""
SC-17: Tests for LLM model fallback and _is_server_error helper.

Run: pytest tests/unit/test_llm_fallback.py -v
"""

from core.llm import _is_server_error


class TestIsServerError:

    def test_500_detected(self):
        assert _is_server_error(Exception("500 Internal Server Error")) is True

    def test_502_detected(self):
        assert _is_server_error(Exception("502 Bad Gateway")) is True

    def test_503_detected(self):
        assert _is_server_error(Exception("503 Service Unavailable")) is True

    def test_529_detected(self):
        assert _is_server_error(Exception("529 overloaded")) is True

    def test_429_not_server_error(self):
        assert _is_server_error(Exception("429 Too Many Requests")) is False

    def test_400_not_server_error(self):
        assert _is_server_error(Exception("400 Bad Request")) is False

    def test_generic_error_not_server(self):
        assert _is_server_error(Exception("something went wrong")) is False

    def test_status_code_attribute(self):
        err = Exception("fail")
        err.status_code = 503
        assert _is_server_error(err) is True

    def test_status_code_400_not_server(self):
        err = Exception("fail")
        err.status_code = 400
        assert _is_server_error(err) is False
