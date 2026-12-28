import json
from pathlib import Path
from unittest.mock import mock_open, patch

import pytest

from yt_ccc.dataset import write_json_atomic

TEMP_FILE = "out.json.unique.tmp"


def test_write_json_atomic_writes_minified_json():
    with (
        patch("yt_ccc.dataset.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.dataset.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.dataset.os.fsync"),
        patch("yt_ccc.dataset.Path.replace"),
    ):
        write_json_atomic("out.json", [{"text": "intro"}])

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)

    assert written == json.dumps(json.loads(written), separators=(",", ":"))


def test_write_json_atomic_writes_non_ascii_text_unchanged():
    with (
        patch("yt_ccc.dataset.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.dataset.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.dataset.os.fsync"),
        patch("yt_ccc.dataset.Path.replace"),
    ):
        write_json_atomic("out.json", [{"text": "café intro"}])

    written = "".join(call.args[0] for call in mock_file().write.call_args_list)

    assert "café intro" in written


def test_write_json_atomic_removes_temp_file_when_replace_fails():
    with (
        patch("yt_ccc.dataset.tempfile.mkstemp", return_value=(3, TEMP_FILE)),
        patch("yt_ccc.dataset.os.fdopen", mock_open()),
        patch("yt_ccc.dataset.os.fsync"),
        patch("yt_ccc.dataset.Path.replace", side_effect=OSError("disk full")),
        patch("yt_ccc.dataset.Path.unlink") as mock_unlink,
        pytest.raises(OSError),
    ):
        write_json_atomic("out.json", [])

    mock_unlink.assert_called_once()


def test_write_json_atomic_replaces_output_file_atomically():
    with (
        patch(
            "yt_ccc.dataset.tempfile.mkstemp",
            return_value=(3, TEMP_FILE),
        ) as mock_mkstemp,
        patch("yt_ccc.dataset.os.fdopen", mock_open()) as mock_file,
        patch("yt_ccc.dataset.os.fsync") as mock_fsync,
        patch("yt_ccc.dataset.Path.replace") as mock_replace,
    ):
        write_json_atomic("out.json", [])

    mock_mkstemp.assert_called_once_with(
        dir=Path("out.json").resolve().parent,
        prefix=".out.json.",
        suffix=".tmp",
    )
    mock_file.assert_called_once_with(3, "w", encoding="utf-8")
    mock_fsync.assert_called_once_with(mock_file.return_value.fileno.return_value)
    mock_replace.assert_called_once_with(Path("out.json"))
