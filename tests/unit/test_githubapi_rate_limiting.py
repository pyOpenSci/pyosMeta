from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("headers", [{}, {"X-RateLimit-Remaining": "10"}])
def test_no_rate_limit(github_api, mocker, headers):
    """Missing headers or remaining requests should not cause a wait."""
    clock = mocker.patch("pyosmeta.github_api.time")
    github_api.handle_rate_limit(Mock(headers=headers))
    clock.sleep.assert_not_called()


@pytest.mark.parametrize(
    ("now", "expected_wait"),
    [(90.25, 10.75), (100, 1), (105, 1)],
)
def test_rate_limit_reached(github_api, mocker, now, expected_wait):
    """Wait until reset plus a second, even if reset has just passed."""
    clock = mocker.patch("pyosmeta.github_api.time")
    clock.time.return_value = now
    response = Mock(
        headers={
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": "100",
        }
    )
    github_api.handle_rate_limit(response)
    clock.sleep.assert_called_once_with(expected_wait)
