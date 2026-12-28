"""Tests for the update-contributors CLI script."""

import sys

from pyosmeta.cli import update_contributors


def test_update_all_refreshes_every_contributor(mocker, tmp_path, monkeypatch):
    """`--update` fetches GitHub data again for people already listed."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys, "argv", ["update-contributors", "--update", "all"]
    )
    mocker.patch.object(
        update_contributors,
        "open_yml_file",
        return_value=[{"github_username": "octocat", "github_image_id": 1}],
    )
    process = mocker.patch.object(
        update_contributors, "ProcessContributors"
    ).return_value
    process.combine_json_data.return_value = {}
    process.return_user_info.return_value = {"location": "Internet"}

    update_contributors.main()

    process.return_user_info.assert_called_once_with("octocat")
