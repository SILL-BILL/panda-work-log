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
from panda_work_log.ui import LogForm, WorkLogApp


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

    def fill(self, minutes="90"):
        self.app.form.project.set("広告動画案件")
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
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.assertEqual(self.app.total.cget("text"), "Total: 90 min (1h 30m)")
        self.assertIn("広告動画案件", self.app.form.project_entry.cget("values"))
        self.app.form.date.set("2024.01.01")
        self.assertEqual(self.app.tree.get_children(), ())
        self.app.form.date.set(today)
        self.select()
        self.app.edit_log()
        dialog = next(child for child in self.root.winfo_children() if isinstance(child, tk.Toplevel))
        form = next(child for child in dialog.winfo_children() if isinstance(child, LogForm))
        form.date.set("2024.02.29")
        form.project.set("Panda WorkLog")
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
        self.assertEqual(self.app.total.cget("text"), "Total: 0 min (0h 0m)")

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
        self.assertEqual(self.app.form.description.get("1.0", "end-1c"), "日本語の作業内容\n確認")
        self.app.form.date.set("invalid")
        self.assertEqual(self.app.total.cget("text"), "Total: —")
        with patch("panda_work_log.ui.messagebox.showerror") as error:
            self.app.show_logs()
            error.assert_called_once()


if __name__ == "__main__":
    unittest.main()
