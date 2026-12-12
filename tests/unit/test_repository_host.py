import pytest

from pyosmeta.models.base import RepositoryHost


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://github.com/pyOpenSci/pyosMeta", RepositoryHost.github),
        ("https://www.github.com/org/repo", RepositoryHost.github),
        ("http://GitHub.com/org/repo", RepositoryHost.github),
        ("github.com/org/repo", RepositoryHost.github),
        ("https://gitlab.com/org/repo", RepositoryHost.gitlab),
        ("https://codeberg.org/org/repo", RepositoryHost.codeberg),
        ("https://bitbucket.org/team/repo", RepositoryHost.bitbucket),
        ("https://example.com/org/repo", RepositoryHost.other),
        # Allowed domains appearing outside the hostname must not match
        ("https://example.com/bitbucket.org/repo", RepositoryHost.other),
        ("https://bitbucket.org.evil.com/repo", RepositoryHost.other),
        ("https://notgithub.com/org/repo", RepositoryHost.other),
        ("https://gitlab.example.com/org/repo", RepositoryHost.other),
        ("", RepositoryHost.other),
    ],
)
def test_repository_host_from_url(url, expected):
    assert RepositoryHost.from_url(url) == expected
