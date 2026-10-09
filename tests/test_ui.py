"""Windows Tk smoke and user-flow tests; use isolated temporary data."""

from datetime import date
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from panda_work_log.storage import FileStorage, StorageError
from panda_work_log.service import WorkLogService
from panda_work_log.ui import LogForm, ProjectDialog, WorkLogApp


class UITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.service = WorkLogService(FileStorage(Path(self.temp.name)))
        self.app = WorkLogApp(self.root, self.service)
        self.root.update()

    def fill(self, minutes="30", hours="1"):
        self.app.form.project.set("広告動画案件")
        self.app.form.hours.set(hours)
        self.app.form.minutes.set(minutes)
        self.app.form.description.insert("1.0", "日本語の作業内容\n確認")

    def select(self):
        self.app.tree.selection_set("0")
        self.root.update()

    def test_current_date_add_filter_edit_delete_and_restart(self):
        today = date.today().strftime("%Y.%m.%d")
        self.assertEqual(self.app.form.date.get(), today)
        self.fill()
        self.app.add_log()
        self.assertEqual(WorkLogService(self.service.storage).logs[0].minutes, 90)
        self.assertEqual(self.app.form.hours.get(), "")
        self.assertEqual(self.app.form.minutes.get(), "")
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.assertEqual(self.app.total.cget("text"), "Total: 1h 30m (1.5h)")
        self.assertEqual(self.app.tree.item("0", "values")[1], "1 h 30 min (1.5h)")
        self.assertIn("広告動画案件", self.app.form.project_entry.cget("values"))
        self.app.form.date.set("2024.01.01")
        self.assertEqual(self.app.tree.get_children(), ())
        self.app.form.date.set(today)
        self.select()
        self.app.edit_log()
        dialog = next(child for child in self.root.winfo_children() if isinstance(child, tk.Toplevel))
        form = next(child for child in dialog.winfo_children() if isinstance(child, LogForm))
        self.assertEqual((form.hours.get(), form.minutes.get()), ("1", "30"))
        form.date.set("2024.02.29")
        form.project.set("Panda WorkLog")
        form.hours.set("0")
        form.minutes.set("45")
        form.description.delete("1.0", "end")
        form.description.insert("1.0", "編集済み")
        buttons = [child for frame in dialog.winfo_children() for child in frame.winfo_children() if isinstance(child, ttk.Button)]
        next(button for button in buttons if button.cget("text") == "Save Changes").invoke()
        self.assertEqual(self.app.form.date.get(), "2024.02.29")
        saved = WorkLogService(self.service.storage).logs[0]
        self.assertEqual((saved.date, saved.project, saved.minutes, saved.description), ("2024.02.29", "Panda WorkLog", 45, "編集済み"))
        self.select()
        with patch("panda_work_log.ui.messagebox.askyesno", return_value=False) as confirm:
            self.app.delete_log()
            confirm.assert_called_once()
        self.assertEqual(len(self.service.logs), 1)
        with patch("panda_work_log.ui.messagebox.askyesno", return_value=True):
            self.app.delete_log()
        self.assertEqual(WorkLogService(self.service.storage).logs, [])
        self.assertEqual(self.app.total.cget("text"), "Total: 0h 0m (0h)")

    def test_invalid_input_and_failed_save_keep_form(self):
        self.fill("abc")
        with patch("panda_work_log.ui.messagebox.showerror") as error:
            self.app.add_log()
            error.assert_called_once()
        self.assertEqual(self.service.logs, [])
        self.app.form.minutes.set("30")
        with patch.object(self.service, "add", side_effect=StorageError("locked")), patch("panda_work_log.ui.messagebox.showerror"):
            self.app.add_log()
        self.assertEqual(self.app.form.minutes.get(), "30")
        self.assertEqual(self.app.form.hours.get(), "1")
        self.assertEqual(self.app.form.description.get("1.0", "end-1c"), "日本語の作業内容\n確認")
        self.app.form.date.set("invalid")
        self.assertEqual(self.app.total.cget("text"), "Total: —")
        with patch("panda_work_log.ui.messagebox.showerror") as error:
            self.app.show_logs()
            error.assert_called_once()


    def test_invalid_duration_keeps_input_and_reports_error(self):
        self.app.form.project.set("広告動画案件")
        for hours, minutes in (("", ""), ("0", "0"), ("-1", "30"), ("1", "60"), ("abc", "5"), ("1", "-1")):
            with self.subTest(hours=hours, minutes=minutes):
                self.app.form.hours.set(hours)
                self.app.form.minutes.set(minutes)
                with patch("panda_work_log.ui.messagebox.showerror") as error:
                    self.app.add_log()
                    error.assert_called_once()
                self.assertEqual(self.service.logs, [])
                self.assertEqual((self.app.form.hours.get(), self.app.form.minutes.get()), (hours, minutes))

    def test_one_field_and_exact_hour_edit_restoration(self):
        self.fill(minutes="", hours="2")
        self.app.add_log()
        self.assertEqual(self.service.logs[0].minutes, 120)
        form = LogForm(self.root, self.service.projects, self.service.logs[0])
        self.addCleanup(form.destroy)
        self.assertEqual((form.hours.get(), form.minutes.get()), ("2", "0"))
        self.fill(minutes="45", hours="")
        self.app.add_log()
        self.assertEqual(self.service.logs[1].minutes, 45)

    def test_project_management_dialog(self):
        self.fill()
        self.app.add_log()
        self.app.manage_projects()
        dialog = next(child for child in self.root.winfo_children() if isinstance(child, ProjectDialog))
        dialog.projects.selection_set(0)
        dialog.select()
        dialog.name.set("変更後")
        dialog.rename_button.invoke()
        self.assertEqual(self.app.form.project.get(), "変更後")
        self.assertEqual(self.app.tree.item("0", "values")[0], "変更後")
        self.assertEqual(self.app.form.project_entry.cget("values"), ("変更後",))
        dialog.projects.selection_set(0)
        dialog.select()
        with patch("panda_work_log.ui.messagebox.askyesno", return_value=False):
            dialog.delete_button.invoke()
        self.assertEqual(self.service.projects, ["変更後"])
        with patch("panda_work_log.ui.messagebox.askyesno", return_value=True):
            dialog.delete_button.invoke()
        self.assertEqual(self.service.projects, [])
        self.assertEqual(self.service.logs[0].project, "変更後")
        self.assertEqual(self.app.form.project_entry.cget("values"), "")
        dialog.destroy()

    def test_stopwatch_pause_stop_transfer_and_reset(self):
        panel = self.app.form.stopwatch_panel
        now = [0.0]
        panel.stopwatch.clock = lambda: now[0]
        self.app.form.hours.set("2")
        self.app.form.minutes.set("10")
        panel.start_button.invoke()
        self.assertIsNotNone(panel.after_id)
        now[0] = 5862
        panel.pause_button.invoke()
        self.assertEqual(panel.pause_button.cget("text"), "Resume")
        self.assertEqual(panel.display.cget("text"), "01:37:42")
        self.assertEqual((self.app.form.hours.get(), self.app.form.minutes.get()), ("2", "10"))
        self.assertIsNone(panel.after_id)
        now[0] += 600
        panel.stop_button.invoke()
        self.assertEqual((self.app.form.hours.get(), self.app.form.minutes.get()), ("1", "38"))
        self.assertEqual(self.service.logs, [])
        panel.reset()
        self.assertEqual(panel.display.cget("text"), "00:00:00")
        self.assertEqual((self.app.form.hours.get(), self.app.form.minutes.get()), ("1", "38"))

    def test_stopwatch_resume_running_stop_and_manual_save(self):
        panel = self.app.form.stopwatch_panel
        now = [0.0]
        panel.stopwatch.clock = lambda: now[0]
        panel.start()
        now[0] = 20
        panel.pause_resume()
        now[0] = 500
        panel.pause_resume()
        now[0] += 10
        panel.refresh()
        self.assertEqual(panel.display.cget("text"), "00:00:30")
        panel.stop()
        self.assertEqual((self.app.form.hours.get(), self.app.form.minutes.get()), ("0", "1"))
        self.assertEqual(self.service.logs, [])
        self.app.form.project.set("測定案件")
        self.app.add_log()
        self.assertEqual(self.service.logs[0].minutes, 1)

    def test_close_confirmation_for_running_and_paused(self):
        panel = self.app.form.stopwatch_panel
        panel.start()
        for paused in (False, True):
            if paused:
                panel.pause_resume()
            with patch("panda_work_log.ui.messagebox.askyesno", return_value=False), patch.object(self.root, "destroy") as destroy:
                self.app.close()
                destroy.assert_not_called()
            with patch("panda_work_log.ui.messagebox.askyesno", return_value=True), patch.object(self.root, "destroy") as destroy:
                self.app.close()
                destroy.assert_called_once()
        panel.reset()
        with patch("panda_work_log.ui.messagebox.askyesno") as confirm, patch.object(self.root, "destroy") as destroy:
            self.app.close()
            confirm.assert_not_called()
            destroy.assert_called_once()


if __name__ == "__main__":
    unittest.main()
