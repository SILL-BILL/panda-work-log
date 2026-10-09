import csv
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from panda_work_log.models import WorkLog, duration_to_minutes, format_time, format_total, validate_date
from panda_work_log.service import WorkLogService
from panda_work_log.storage import FileStorage, StorageError


class WorkLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.storage = FileStorage(Path(self.temp.name) / "data")
        self.service = WorkLogService(self.storage)

    def log(self, project="広告動画案件", minutes="90", day="2026.10.05"):
        return WorkLog.from_input(day, project, minutes, 'モーション修正, "確認"\nUnity実機確認 🐼')

    def test_first_start_has_no_logs_or_projects(self):
        self.assertEqual(self.service.logs, [])
        self.assertEqual(self.service.projects, [])

    def test_duration_conversion(self):
        for hours, minutes, expected in (("0", "45", 45), ("1", "30", 90), ("2", "00", 120), ("", "45", 45), ("2", "", 120), (" 1 ", " 59 ", 119)):
            with self.subTest(hours=hours, minutes=minutes):
                self.assertEqual(duration_to_minutes(hours, minutes), expected)

    def test_time_display(self):
        for minutes, total, row in (
            (450, "7h 30m (7.5h)", "7 h 30 min (7.5h)"),
            (375, "6h 15m (6.25h)", "6 h 15 min (6.25h)"),
            (480, "8h 0m (8h)", "8 h 0 min (8h)"),
            (380, "6h 20m (6.33h)", "6 h 20 min (6.33h)"),
            (90, "1h 30m (1.5h)", "1 h 30 min (1.5h)"),
            (0, "0h 0m (0h)", "0 h 0 min (0h)"),
        ):
            with self.subTest(minutes=minutes):
                self.assertEqual(format_total(minutes), "Total: " + total)
                self.assertEqual(format_time(minutes), row)

    def test_project_rename_changes_matching_logs_only(self):
        self.service.add(self.log())
        self.service.add(self.log(day="2026.10.06"))
        self.service.add(self.log(project="広告動画案件2"))
        self.service.rename_project("広告動画案件", " 新しい案件 ")
        restarted = WorkLogService(self.storage)
        self.assertEqual(restarted.projects, ["新しい案件", "広告動画案件2"])
        self.assertEqual([log.project for log in restarted.logs], ["新しい案件", "新しい案件", "広告動画案件2"])
        self.assertEqual([log.minutes for log in restarted.logs], [90, 90, 90])

    def test_project_delete_preserves_logs_and_stays_deleted(self):
        self.service.add(self.log())
        before = self.storage.logs_path.read_bytes()
        self.service.delete_project("広告動画案件")
        self.assertEqual(self.storage.logs_path.read_bytes(), before)
        restarted = WorkLogService(self.storage)
        self.assertEqual(restarted.projects, [])
        self.assertEqual(restarted.logs, [self.log()])
        restarted.add(self.log(project="別案件"))
        self.assertEqual(WorkLogService(self.storage).projects, ["別案件"])
        restarted.add(self.log())
        self.assertEqual(WorkLogService(self.storage).projects, ["別案件", "広告動画案件"])

    def test_project_validation_and_failed_save(self):
        self.service.add(self.log())
        self.service.add(self.log(project="別案件"))
        for old, new in (("広告動画案件", ""), ("広告動画案件", "別案件"), ("存在しない", "新規")):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                self.service.rename_project(old, new)
        with patch.object(self.storage, "save_projects", side_effect=StorageError("locked")):
            with self.assertRaises(StorageError):
                self.service.rename_project("広告動画案件", "変更先")
            with self.assertRaises(StorageError):
                self.service.delete_project("広告動画案件")
        self.assertEqual(self.service.projects, ["広告動画案件", "別案件"])
        self.assertEqual(self.service.logs[0].project, "広告動画案件")

    def test_invalid_duration(self):
        for hours, minutes in (("", ""), ("0", "0"), ("-1", "5"), ("1", "-1"), ("abc", "5"), ("1", "abc"), ("1", "60"), ("1.5", "5"), ("1", "1.5"), ("1", "９"), ("9" * 5000, "1")):
            with self.subTest(hours=hours, minutes=minutes), self.assertRaises(ValueError):
                duration_to_minutes(hours, minutes)

    def test_input_validation(self):
        for invalid in ("", "abc", "0", "-1", "1.5", "+2", "９０"):
            with self.subTest(minutes=invalid), self.assertRaises(ValueError):
                self.log(minutes=invalid)
        with self.assertRaises(ValueError):
            self.log(project="  ")
        for invalid in ("2026.02.29", "2026.2.01", "2026-10-05", "", "2026.13.01"):
            with self.subTest(date=invalid), self.assertRaises(ValueError):
                validate_date(invalid)
        self.assertEqual(validate_date("2024.02.29"), "2024.02.29")
        self.assertEqual(self.log(project=" 社内作業 ", minutes=" 30 ").project, "社内作業")

    def test_japanese_csv_round_trip_and_header(self):
        self.service.add(self.log())
        self.assertTrue(self.storage.logs_path.read_bytes().startswith(b"\xef\xbb\xbf"))
        with self.storage.logs_path.open(encoding="utf-8-sig", newline="") as stream:
            self.assertEqual(next(csv.reader(stream)), self.storage.FIELDS)
        restarted = WorkLogService(self.storage)
        self.assertEqual(restarted.logs, [self.log()])
        self.assertEqual(restarted.projects, ["広告動画案件"])

    def test_filter_total_and_project_deduplication(self):
        self.service.add(self.log())
        self.service.add(self.log(minutes="45"))
        self.service.add(self.log(project="社内作業", minutes="30"))
        self.service.add(self.log(day="2026.10.04", minutes="10"))
        rows = self.service.for_date("2026.10.05")
        self.assertEqual(format_total(sum(log.minutes for _, log in rows)), "Total: 2h 45m (2.75h)")
        self.assertEqual(self.service.for_date("2026.10.06"), [])
        self.assertEqual(self.service.projects, ["広告動画案件", "社内作業"])
        self.assertEqual(json.loads(self.storage.projects_path.read_text(encoding="utf-8"))["projects"], self.service.projects)

    def test_edit_and_delete_duplicate_rows_by_index(self):
        self.service.add(self.log())
        self.service.add(self.log())
        changed = self.log(project="Panda WorkLog", minutes="15", day="2026.10.06")
        self.service.update(1, changed)
        self.assertEqual(WorkLogService(self.storage).logs, [self.log(), changed])
        self.service.delete(0)
        self.assertEqual(WorkLogService(self.storage).logs, [changed])
        self.service.delete(0)
        restarted = WorkLogService(self.storage)
        self.assertEqual(restarted.logs, [])
        self.assertEqual(restarted.projects, ["広告動画案件", "Panda WorkLog"])

    def test_missing_history_recovered_from_csv(self):
        self.service.add(self.log())
        self.storage.projects_path.unlink()
        self.assertEqual(WorkLogService(self.storage).projects, ["広告動画案件"])

    def test_bad_csv_is_reported_and_not_overwritten(self):
        self.storage.data_dir.mkdir()
        cases = (b"broken", b"\xff\xfe", b"date,project,minutes,description\n2026.10.05,A,0,test\n", b"date,project,minutes,description\n2026.10.05,A,1\n", b'date,project,minutes,description\n2026.10.05,A,1,"unclosed')
        for content in cases:
            with self.subTest(content=content):
                self.storage.logs_path.write_bytes(content)
                with self.assertRaises(StorageError):
                    WorkLogService(self.storage)
                self.assertEqual(self.storage.logs_path.read_bytes(), content)

    def test_bad_json_is_reported_and_not_overwritten(self):
        self.storage.data_dir.mkdir()
        for content in ('{', '[]', '{"projects": [1]}', '{"projects": [""]}'):
            with self.subTest(content=content):
                self.storage.projects_path.write_text(content, encoding="utf-8")
                with self.assertRaises(StorageError):
                    WorkLogService(self.storage)
                self.assertEqual(self.storage.projects_path.read_text(encoding="utf-8"), content)

    def test_failed_write_preserves_csv_and_memory(self):
        self.service.add(self.log())
        before = self.storage.logs_path.read_bytes()
        with patch("panda_work_log.storage.os.replace", side_effect=PermissionError("locked")):
            with self.assertRaises(StorageError):
                self.service.delete(0)
        self.assertEqual(self.storage.logs_path.read_bytes(), before)
        self.assertEqual(self.service.logs, [self.log()])
        self.assertEqual(list(self.storage.data_dir.glob("*.tmp")), [])
        with patch.object(self.storage, "save_logs", side_effect=StorageError("CSV locked")):
            with self.assertRaises(StorageError):
                self.service.add(self.log(project="新規案件"))
        self.assertEqual(self.storage.logs_path.read_bytes(), before)
        self.assertEqual(self.service.logs, [self.log()])
        self.assertEqual(self.service.projects, ["広告動画案件"])


if __name__ == "__main__":
    unittest.main()
