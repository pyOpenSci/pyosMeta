import logging
from unittest.mock import call, patch

import pytest
import requests

from pyosmeta.github_api import GitHubAPI, GitHubAPIError


class TestGitHubAPI:
    @pytest.fixture(autouse=True)
    def setup_api(self, github_api, mocker, mock_github_token):
        """Give each test its own client and a successful first page."""
        self.api = github_api
        response = requests.Response()
        response.status_code = 200
        response.headers["X-RateLimit-Remaining"] = "10"
        mocker.patch.object(
            response, "json", return_value=[{"id": 1, "name": "repo1"}]
        )
        self.mock_get = mocker.patch("requests.get", return_value=response)

    def test_single_page_response(self):
        """A response without a next link ends pagination."""
        result = self.api._get_response_rest(
            "https://api.github.com/repos/test"
        )
        assert result == [{"id": 1, "name": "repo1"}]
        self.mock_get.assert_called_once()

    def test_multi_page_response(self, mocker):
        """Wait for the reset before following the exact next link."""
        url = "https://api.github.com/repos/test"
        next_url = f"{url}?after=abc&per_page=1"
        first = self.mock_get.return_value
        first.headers.update(
            {
                "Link": f'<{next_url}>; rel="next", <{url}?page=9>; rel="last"',
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": "110",
            }
        )
        last = requests.Response()
        last.status_code = 200
        last.headers["Link"] = f'<{url}>; rel="prev"'
        mocker.patch.object(
            last, "json", return_value=[{"id": 2, "name": "repo2"}]
        )
        self.mock_get.side_effect = [first, last]

        clock = mocker.patch("pyosmeta.github_api.time")
        clock.time.return_value = 100
        events = mocker.Mock()
        events.attach_mock(self.mock_get, "get")
        events.attach_mock(clock.sleep, "sleep")

        result = self.api._get_response_rest(url, token="pagination-test")

        assert result == [
            {"id": 1, "name": "repo1"},
            {"id": 2, "name": "repo2"},
        ]
        headers = {"Authorization": "token pagination-test"}
        assert events.method_calls == [
            call.get(url, headers=headers),
            call.sleep(11),
            call.get(next_url, headers=headers),
        ]

    def test_rate_limit_on_next_page(self):
        """An exhausted second page must not look like a complete result."""
        url = "https://api.github.com/repos/test"
        next_url = f"{url}?page=2"
        first = self.mock_get.return_value
        first.headers["Link"] = f'<{next_url}>; rel="next"'
        exhausted = requests.Response()
        exhausted.status_code = 403
        exhausted.headers["X-RateLimit-Remaining"] = "0"
        self.mock_get.side_effect = [first, exhausted]

        with pytest.raises(
            GitHubAPIError, match="rate limit exhausted"
        ) as exc:
            self.api._get_response_rest(url)

        assert next_url in str(exc.value)
        assert self.mock_get.call_count == 2

    @patch.object(GitHubAPI, "handle_rate_limit")
    def test_rate_limit_handling(self, mock_handle_rate_limit):
        """Test that rate limiting is handled correctly."""
        result = self.api._get_response_rest(
            "https://api.github.com/repos/test"
        )
        assert result == [{"id": 1, "name": "repo1"}]
        mock_handle_rate_limit.assert_called_once_with(
            self.mock_get.return_value
        )

    def test_unauthorized_request(self):
        """Test that a 401 response raises GitHubAPIError instead of
        being silently swallowed."""
        self.mock_get.return_value.status_code = 401

        with pytest.raises(GitHubAPIError, match="401 Unauthorized"):
            self.api._get_response_rest("https://api.github.com/repos/test")

    @pytest.mark.parametrize(
        ("reset", "expected"),
        [("1700000000", "2023-11-14 22:13:20 UTC"), ("invalid", "unknown")],
    )
    def test_forbidden_rate_limit_exhausted(self, reset, expected):
        """Report the reset time when available, tolerating invalid headers."""
        self.mock_get.return_value.status_code = 403
        self.mock_get.return_value.headers = {
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": reset,
        }

        with pytest.raises(
            GitHubAPIError, match="rate limit exhausted"
        ) as exc:
            self.api._get_response_rest("https://api.github.com/repos/test")

        assert expected in str(exc.value)

    def test_forbidden_permission_denied(self, caplog):
        """Test that a 403 without an exhausted rate limit returns the
        results collected so far and logs a warning, without raising."""
        self.mock_get.return_value.status_code = 403
        self.mock_get.return_value.headers = {}

        with caplog.at_level(logging.WARNING):
            result = self.api._get_response_rest(
                "https://api.github.com/repos/test"
            )

        assert result == []
        assert "Forbidden" in caplog.text

    def test_general_http_error(self):
        """Test handling of a general HTTP error (e.g., 500)."""
        self.mock_get.return_value.status_code = 500

        with pytest.raises(requests.HTTPError):
            self.api._get_response_rest("https://api.github.com/repos/test")
