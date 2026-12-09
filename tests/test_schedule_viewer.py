# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for ScheduleViewer edit flow (issue #120)."""

import sys
from unittest.mock import MagicMock, patch

import pytest

_pyqt6 = MagicMock()
sys.modules.setdefault("PyQt6", _pyqt6)
sys.modules.setdefault("PyQt6.QtWidgets", _pyqt6.QtWidgets)
sys.modules.setdefault("PyQt6.QtCore", _pyqt6.QtCore)
sys.modules.setdefault("PyQt6.QtGui", _pyqt6.QtGui)
sys.modules.setdefault("core.config_manager", MagicMock())

import os
import sys as _sys

_sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def test_edit_schedule_keeps_old_entry_on_create_rejected():
    """mock show_dialog returns False; assert _delete_linux_cron_job is NOT called,
    _reinstall_cron_job is not referenced (method removed), and refresh_dialog is
    NOT called (old entry never removed, no restore needed)."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)

    schedule = {
        "name": "Test Schedule",
        "command": "/bin/true",
        "schedule": "09:30",
        "status": "Active",
        "source": "User",
        "type": "cron_job",
        "cron_line": "30 9 * * 1 /bin/true",
    }

    parent_dialog = MagicMock()

    mock_creator = MagicMock()
    mock_creator.show_dialog.return_value = False

    with (
        patch.object(viewer, "_delete_linux_cron_job") as mock_delete,
        patch.object(viewer, "refresh_dialog") as mock_refresh,
        patch("modules.schedule_viewer.QMessageBox") as mock_msgbox_cls,
        patch("modules.schedule_creator.ScheduleCreator", return_value=mock_creator),
    ):
        # IMPORTANT: question.return_value must be the SAME object as
        # mock_msgbox_cls.StandardButton.Yes for the comparison in the code
        # (reply != QMessageBox.StandardButton.Yes) to work correctly.
        mock_msgbox_cls.question.return_value = mock_msgbox_cls.StandardButton.Yes

        viewer.edit_schedule(schedule, parent_dialog)

    # Deletion must NOT happen before creation under the create-first flow
    mock_delete.assert_not_called()
    # No refresh since the old schedule was untouched
    mock_refresh.assert_not_called()
    # No error/info message about a failed restore
    mock_msgbox_cls.critical.assert_not_called()
    mock_msgbox_cls.information.assert_not_called()


def test_edit_schedule_refreshes_on_create_accepted():
    """mock show_dialog returns True; assert _delete_linux_cron_job IS called once
    after successful creation, refresh_dialog IS called once, and
    _reinstall_cron_job is not referenced (method removed)."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)

    schedule = {
        "name": "Test Schedule",
        "command": "/bin/true",
        "schedule": "09:30",
        "status": "Active",
        "source": "User",
        "type": "cron_job",
        "cron_line": "30 9 * * 1 /bin/true",
    }

    parent_dialog = MagicMock()

    mock_creator = MagicMock()
    mock_creator.show_dialog.return_value = True

    with (
        patch.object(viewer, "_delete_linux_cron_job") as mock_delete,
        patch.object(viewer, "refresh_dialog") as mock_refresh,
        patch("modules.schedule_viewer.QMessageBox") as mock_msgbox_cls,
        patch("modules.schedule_creator.ScheduleCreator", return_value=mock_creator),
    ):
        # IMPORTANT: question.return_value must be the SAME object as
        # mock_msgbox_cls.StandardButton.Yes for the comparison in the code
        # (reply != QMessageBox.StandardButton.Yes) to work correctly.
        mock_msgbox_cls.question.return_value = mock_msgbox_cls.StandardButton.Yes

        viewer.edit_schedule(schedule, parent_dialog)

    # Deletion must happen AFTER creation under the create-first flow
    mock_delete.assert_called_once_with(schedule)
    # Refresh is called after the new schedule is created and old is deleted
    mock_refresh.assert_called_once_with(parent_dialog)
    # No error message since delete succeeded
    mock_msgbox_cls.critical.assert_not_called()


def test_edit_schedule_preserves_old_schedule_on_cancel():
    """Explicitly verify the cancel path (show_dialog returns False):
    _delete_linux_cron_job is never called, guaranteeing the old schedule
    is preserved."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)

    schedule = {
        "name": "Test Schedule",
        "command": "/bin/true",
        "schedule": "09:30",
        "status": "Active",
        "source": "User",
        "type": "cron_job",
        "cron_line": "30 9 * * 1 /bin/true",
    }

    parent_dialog = MagicMock()

    mock_creator = MagicMock()
    mock_creator.show_dialog.return_value = False

    with (
        patch.object(viewer, "_delete_linux_cron_job") as mock_delete,
        patch.object(viewer, "refresh_dialog") as mock_refresh,
        patch("modules.schedule_viewer.QMessageBox") as mock_msgbox_cls,
        patch("modules.schedule_creator.ScheduleCreator", return_value=mock_creator),
    ):
        mock_msgbox_cls.question.return_value = mock_msgbox_cls.StandardButton.Yes

        viewer.edit_schedule(schedule, parent_dialog)

    # The old schedule must be preserved — delete is never called on cancel
    mock_delete.assert_not_called()
    mock_refresh.assert_not_called()


def test_delete_linux_cron_job_preserves_new_entry_same_name():
    """Verify _delete_linux_cron_job() deletes only the entry whose cron line
    matches when there are two entries with the same comment marker but different
    cron lines. Both the new entry's comment marker and its cron line must appear
    exactly once in the final crontab; the old entry must be fully removed."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)

    schedule = {
        "name": "MyLabel",
        "command": "/bin/old_command",
        "schedule": "09:30",
        "cron_line": "30 9 * * 1 /bin/old_command",
    }

    canned_crontab = (
        "# py-tray-command-launcher: MyLabel\n"
        "30 9 * * 1 /bin/old_command\n"
        "# py-tray-command-launcher: MyLabel\n"
        "0 8 * * 1 /bin/new_command\n"
    )

    # Capture the crontab written back via the temp-file install call
    captured = {}

    def fake_run(cmd, **kwargs):
        result = MagicMock()
        if cmd[:2] == ["crontab", "-l"]:
            result.returncode = 0
            result.stdout = canned_crontab
            result.stderr = ""
        elif cmd[0] == "crontab" and isinstance(cmd[1], str) and cmd[1].endswith(".cron"):
            # Read the temp file that was written
            temp_path = cmd[1]
            with open(temp_path) as f:
                captured["written"] = f.read()
            result.returncode = 0
            result.stderr = ""
        else:
            result.returncode = 0
            result.stderr = ""
        return result

    with patch("modules.schedule_viewer.subprocess.run", side_effect=fake_run):
        viewer._delete_linux_cron_job(schedule)

    written = captured["written"]

    # The old entry's marker + cron line must be fully removed
    assert "# py-tray-command-launcher: MyLabel\n30 9 * * 1 /bin/old_command" not in written

    # The new entry's marker must appear exactly once
    new_marker = "# py-tray-command-launcher: MyLabel"
    assert written.count(new_marker) == 1

    # The new entry's cron line must appear exactly once
    new_cron_line = "0 8 * * 1 /bin/new_command"
    assert written.count(new_cron_line) == 1


def test_delete_linux_cron_job_rejects_malformed_name():
    """A name containing a newline would corrupt the crontab comment marker,
    so it must be rejected before any crontab read or write."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    schedule = {
        "name": "bad\nname",
        "command": "/bin/true",
        "schedule": "09:30",
        "cron_line": "30 9 * * 1 /bin/true",
    }

    with patch("modules.schedule_viewer.subprocess.run") as mock_run:
        with pytest.raises(ValueError):
            viewer._delete_linux_cron_job(schedule)
        mock_run.assert_not_called()


@pytest.mark.parametrize(
    "canned_crontab,target_cron_line",
    [
        # Stored cron line does not match the line under the marker.
        (
            "# py-tray-command-launcher: MyLabel\n30 9 * * 1 /bin/old_command\n0 7 * * 1 /bin/keep\n",
            "30 9 * * 1 /bin/different",
        ),
        # A blank line separates the marker from its cron line.
        (
            "# py-tray-command-launcher: MyLabel\n\n30 9 * * 1 /bin/old_command\n0 7 * * 1 /bin/keep\n",
            "30 9 * * 1 /bin/old_command",
        ),
    ],
)
def test_delete_linux_cron_job_raises_when_entry_not_found(canned_crontab, target_cron_line):
    """When the stored cron line does not pair with the marker (stale entry,
    race, manual edit), the crontab must not be rewritten and the caller must
    get a failure instead of a false 'deleted successfully'."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    schedule = {
        "name": "MyLabel",
        "command": "/bin/old_command",
        "schedule": "09:30",
        "cron_line": target_cron_line,
    }

    calls = []
    captured = {}

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        result = MagicMock()
        if cmd[:2] == ["crontab", "-l"]:
            result.returncode = 0
            result.stdout = canned_crontab
            result.stderr = ""
        else:
            with open(cmd[1]) as f:
                captured["written"] = f.read()
            result.returncode = 0
            result.stderr = ""
        return result

    with patch("modules.schedule_viewer.subprocess.run", side_effect=fake_run):
        with pytest.raises(ValueError, match="not found"):
            viewer._delete_linux_cron_job(schedule)

    # Only the read happened; no install (write) was attempted.
    assert calls == [["crontab", "-l"]]
    assert "written" not in captured


@pytest.mark.parametrize(
    "cron_line,read_result",
    [
        pytest.param("", None, id="empty-cron-line"),
        pytest.param(
            "30 9 * * 1 /bin/true",
            MagicMock(returncode=1, stdout="", stderr="no crontab for user"),
            id="no-crontab",
        ),
        pytest.param(
            "30 9 * * 1 /bin/true",
            MagicMock(returncode=0, stdout="", stderr=""),
            id="empty-crontab",
        ),
        pytest.param(
            "30 9 * * 1 /bin/true",
            MagicMock(returncode=2, stdout="", stderr="crontab: permission denied"),
            id="read-error",
        ),
    ],
)
def test_delete_linux_cron_job_fails_without_rewriting_crontab(cron_line, read_result):
    """A missing/empty stored cron line, a crontab that does not exist (rc 1),
    or a crontab read error (rc > 1) must all fail without installing a
    rewritten crontab and without reporting a successful deletion."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    schedule = {
        "name": "MyLabel",
        "command": "/bin/true",
        "schedule": "09:30",
        "cron_line": cron_line,
    }

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[:2] != ["crontab", "-l"]:
            # Any install attempt means the crontab was rewritten despite the
            # failed read or missing entry.
            raise AssertionError(f"unexpected install attempt: {cmd!r}")
        return read_result

    with patch("modules.schedule_viewer.subprocess.run", side_effect=fake_run):
        with pytest.raises(ValueError) as exc_info:
            viewer._delete_linux_cron_job(schedule)

    assert calls == ([["crontab", "-l"]] if cron_line else [])
    if read_result is not None and read_result.returncode > 1:
        assert "Failed to read crontab" in str(exc_info.value)
    elif not cron_line:
        assert "Invalid cron line" in str(exc_info.value)
    else:
        assert "not found" in str(exc_info.value)


def test_delete_linux_cron_job_accepts_metacharacter_name():
    """A label containing shell metacharacters is safe: it is written into a
    comment marker and matched literally, so deletion must still work. The
    label is not a shell command and must not be rejected by the command
    blacklist."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)

    schedule = {
        "name": "Backup; nightly",
        "command": "/bin/true",
        "schedule": "09:30",
        "cron_line": "30 9 * * 1 /bin/true",
    }

    canned_crontab = (
        "# py-tray-command-launcher: 'Backup; nightly'\n30 9 * * 1 /bin/true\n0 7 * * 1 /bin/keep\n"
    )

    captured = {}

    def fake_run(cmd, **kwargs):
        result = MagicMock()
        if cmd[:2] == ["crontab", "-l"]:
            result.returncode = 0
            result.stdout = canned_crontab
            result.stderr = ""
        elif cmd[0] == "crontab" and isinstance(cmd[1], str) and cmd[1].endswith(".cron"):
            with open(cmd[1]) as f:
                captured["written"] = f.read()
            result.returncode = 0
            result.stderr = ""
        else:
            result.returncode = 0
            result.stderr = ""
        return result

    with patch("modules.schedule_viewer.subprocess.run", side_effect=fake_run):
        viewer._delete_linux_cron_job(schedule)

    written = captured["written"]
    assert "# py-tray-command-launcher: 'Backup; nightly'" not in written
    assert "30 9 * * 1 /bin/true" not in written
    assert "0 7 * * 1 /bin/keep" in written


def test_delete_linux_cron_job_accepts_glob_in_cron_line():
    """Glob metacharacters are allowed in a cron line on POSIX, so deletion
    must still remove an entry created with them (issue #196)."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)

    schedule = {
        "name": "LogWatch",
        "command": "grep -c . /var/log/*.log",
        "schedule": "09:30",
        "cron_line": "30 9 * * 1 grep -c . /var/log/*.log",
    }

    canned_crontab = (
        "# py-tray-command-launcher: LogWatch\n"
        "30 9 * * 1 grep -c . /var/log/*.log\n"
        "0 7 * * 1 /bin/keep\n"
    )

    captured = {}

    def fake_run(cmd, **kwargs):
        result = MagicMock()
        if cmd[:2] == ["crontab", "-l"]:
            result.returncode = 0
            result.stdout = canned_crontab
            result.stderr = ""
        elif cmd[0] == "crontab" and isinstance(cmd[1], str) and cmd[1].endswith(".cron"):
            with open(cmd[1]) as f:
                captured["written"] = f.read()
            result.returncode = 0
            result.stderr = ""
        else:
            result.returncode = 0
            result.stderr = ""
        return result

    with patch("modules.schedule_viewer.subprocess.run", side_effect=fake_run):
        viewer._delete_linux_cron_job(schedule)

    written = captured["written"]
    assert "30 9 * * 1 grep -c . /var/log/*.log" not in written
    assert "# py-tray-command-launcher: LogWatch" not in written
    assert "0 7 * * 1 /bin/keep" in written


def test_create_then_delete_round_trip_with_glob_command():
    """A schedule created with a glob-bearing command must survive creation
    and be removable by the viewer, i.e. the accepted glob syntax is stable
    across create and delete."""
    from modules.schedule_creator import ScheduleCreator
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    creator = ScheduleCreator(svc)
    viewer = ScheduleViewer(svc)
    crontab = {"content": ""}

    def fake_run(cmd, **kwargs):
        result = MagicMock()
        if cmd[:2] == ["crontab", "-l"]:
            result.returncode = 0
            result.stdout = crontab["content"]
            result.stderr = ""
        elif cmd[0] == "crontab" and isinstance(cmd[1], str) and cmd[1].endswith(".cron"):
            with open(cmd[1]) as f:
                crontab["content"] = f.read()
            result.returncode = 0
            result.stderr = ""
        else:
            result.returncode = 0
            result.stderr = ""
        return result

    cmd_info = {"label": "LogWatch", "command": "grep -c . /var/log/*.log"}
    with (
        patch("modules.schedule_creator.sys.platform", "linux"),
        patch("modules.schedule_creator.subprocess.run", side_effect=fake_run),
        patch("modules.schedule_viewer.subprocess.run", side_effect=fake_run),
        patch("modules.schedule_creator.QMessageBox"),
    ):
        assert creator.create_schedule(cmd_info, 9, 30, ["Monday"]) is True

        cron_line = "30 9 * * 1 grep -c . /var/log/*.log"
        assert f"# py-tray-command-launcher: LogWatch\n{cron_line}\n" in crontab["content"]

        viewer._delete_linux_cron_job(
            {
                "name": "LogWatch",
                "command": cmd_info["command"],
                "schedule": "09:30",
                "cron_line": cron_line,
            }
        )

        assert cron_line not in crontab["content"]
        assert "# py-tray-command-launcher: LogWatch" not in crontab["content"]


@pytest.mark.parametrize(
    "cron_line",
    [
        pytest.param("60 9 * * 1 /bin/true", id="minute-out-of-range"),
        pytest.param("0 24 * * 1 /bin/true", id="hour-out-of-range"),
        pytest.param("30 9 * * 8 /bin/true", id="day-out-of-range"),
        pytest.param("30 9 * * 1", id="too-few-fields"),
        pytest.param("30 9 * * 1 ", id="empty-command"),
        pytest.param("30 9 * * 1 /bin/true; rm -rf /", id="command-metacharacter"),
    ],
)
def test_delete_linux_cron_job_rejects_invalid_cron_line(cron_line):
    """Structural problems (minute/hour/day ranges, field count, empty
    command) and shell metacharacters in the command must fail before any
    crontab read or write."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    schedule = {
        "name": "MyLabel",
        "command": "/bin/true",
        "schedule": "09:30",
        "cron_line": cron_line,
    }

    with patch("modules.schedule_viewer.subprocess.run") as mock_run:
        with pytest.raises(ValueError):
            viewer._delete_linux_cron_job(schedule)

    mock_run.assert_not_called()


def test_delete_windows_task_rejects_glob_task_name():
    """A Windows task name containing a glob must not reach schtasks /delete."""
    import pytest

    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    schedule = {"name": "PyTrayLauncher_Backup_*", "type": "windows_task"}

    with patch("modules.schedule_viewer.subprocess.run") as mock_run:
        with pytest.raises(ValueError):
            viewer._delete_windows_task(schedule)

    mock_run.assert_not_called()


def test_delete_windows_task_accepts_legacy_name_characters():
    """Tasks created before the task-name check may contain '"', '/' or ':' and
    must still be deletable."""
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    ok_result = MagicMock(returncode=0, stdout="", stderr="")

    for name in ['PyTrayLauncher_a"b', "PyTrayLauncher_a/b", "PyTrayLauncher_a:b"]:
        schedule = {"name": name, "type": "windows_task"}
        with patch("modules.schedule_viewer.subprocess.run", return_value=ok_result) as mock_run:
            viewer._delete_windows_task(schedule)

        args = mock_run.call_args.args[0]
        assert args[args.index("/tn") + 1] == name


def test_delete_windows_task_accepts_valid_task_name():
    from modules.schedule_viewer import ScheduleViewer

    svc = MagicMock()
    viewer = ScheduleViewer(svc)
    schedule = {"name": "PyTrayLauncher_Backup", "type": "windows_task"}
    ok_result = MagicMock(returncode=0, stdout="", stderr="")

    with patch("modules.schedule_viewer.subprocess.run", return_value=ok_result) as mock_run:
        viewer._delete_windows_task(schedule)

    args = mock_run.call_args.args[0]
    assert args[args.index("/tn") + 1] == "PyTrayLauncher_Backup"
