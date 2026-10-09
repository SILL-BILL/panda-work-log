"""Tkinter/ttk desktop UI."""

from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__
from .models import WorkLog, duration_to_minutes, format_time, format_total, split_minutes, validate_date
from .service import WorkLogService
from .storage import FileStorage, StorageError
from .stopwatch import Stopwatch, format_elapsed, rounded_minutes


class StopwatchPanel(ttk.Frame):
    def __init__(self, parent, on_stop):
        super().__init__(parent)
        self.stopwatch = Stopwatch()
        self.on_stop = on_stop
        self.after_id = None
        self.display = ttk.Label(self, text="00:00:00", font=("Segoe UI", 13, "bold"))
        self.display.pack(anchor="w")
        buttons = ttk.Frame(self)
        buttons.pack(anchor="w", pady=(4, 0))
        self.start_button = ttk.Button(buttons, text="Start", width=7, command=self.start)
        self.start_button.pack(side="left")
        self.pause_button = ttk.Button(buttons, text="Pause", width=7, command=self.pause_resume)
        self.pause_button.pack(side="left", padx=3)
        self.stop_button = ttk.Button(buttons, text="Stop", width=7, command=self.stop)
        self.stop_button.pack(side="left")
        ttk.Button(buttons, text="Reset", width=7, command=self.reset).pack(side="left", padx=3)
        self.refresh()

    def cancel_tick(self):
        if self.after_id is not None:
            self.after_cancel(self.after_id)
            self.after_id = None

    def refresh(self):
        self.cancel_tick()
        state = self.stopwatch.state
        self.display.configure(text=format_elapsed(self.stopwatch.elapsed))
        self.start_button.configure(state="normal" if state in ("idle", "stopped") else "disabled")
        self.pause_button.configure(text="Resume" if state == "paused" else "Pause", state="normal" if state in ("running", "paused") else "disabled")
        self.stop_button.configure(state="normal" if state in ("running", "paused") else "disabled")
        if state == "running":
            self.after_id = self.after(200, self.tick)

    def tick(self):
        self.after_id = None
        self.refresh()

    def start(self):
        self.stopwatch.start()
        self.refresh()

    def pause_resume(self):
        if self.stopwatch.state == "running":
            self.stopwatch.pause()
        elif self.stopwatch.state == "paused":
            self.stopwatch.resume()
        self.refresh()

    def stop(self):
        if self.stopwatch.state not in ("running", "paused"):
            return
        elapsed = self.stopwatch.stop()
        self.refresh()
        self.on_stop(rounded_minutes(elapsed))

    def reset(self):
        self.stopwatch.reset()
        self.refresh()

    def destroy(self):
        self.cancel_tick()
        super().destroy()


class LogForm(ttk.Frame):
    def __init__(self, parent, projects, log=None, with_stopwatch=False):
        super().__init__(parent, padding=12)
        self.columnconfigure(1, weight=1)
        self.date = tk.StringVar(value=log.date if log else date.today().strftime("%Y.%m.%d"))
        self.project = tk.StringVar(value=log.project if log else "")
        hours, minutes = split_minutes(log.minutes) if log else (0, 0)
        self.hours = tk.StringVar(value=str(hours) if log else "")
        self.minutes = tk.StringVar(value=str(minutes) if log else "")
        ttk.Label(self, text="Date").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=5)
        self.date_entry = ttk.Entry(self, textvariable=self.date, width=16)
        self.date_entry.grid(row=0, column=1, sticky="w", pady=5)
        ttk.Label(self, text="yyyy.mm.dd").grid(row=0, column=2, padx=8)
        ttk.Label(self, text="Project").grid(row=1, column=0, sticky="w", pady=5)
        self.project_entry = ttk.Combobox(self, textvariable=self.project, values=projects)
        self.project_entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=5)
        ttk.Label(self, text="Work Time").grid(row=2, column=0, sticky="w", pady=5)
        time_fields = ttk.Frame(self)
        time_fields.grid(row=2, column=1, columnspan=2, sticky="w", pady=5)
        ttk.Entry(time_fields, textvariable=self.hours, width=8).pack(side="left")
        ttk.Label(time_fields, text="h").pack(side="left", padx=(6, 16))
        ttk.Entry(time_fields, textvariable=self.minutes, width=8).pack(side="left")
        ttk.Label(time_fields, text="min").pack(side="left", padx=6)
        if with_stopwatch:
            self.stopwatch_panel = StopwatchPanel(time_fields, self.set_minutes)
            self.stopwatch_panel.pack(side="left", padx=(16, 0))
        ttk.Label(self, text="Description").grid(row=3, column=0, sticky="nw", pady=5)
        self.description = tk.Text(self, height=4, wrap="word", font="TkDefaultFont", undo=True)
        self.description.grid(row=3, column=1, columnspan=2, sticky="ew", pady=5)
        if log:
            self.description.insert("1.0", log.description)

    def value(self):
        minutes = duration_to_minutes(self.hours.get(), self.minutes.get())
        return WorkLog.from_input(
            self.date.get(), self.project.get(), str(minutes),
            self.description.get("1.0", "end-1c"),
        )

    def set_minutes(self, total):
        hours, minutes = split_minutes(total)
        self.hours.set(str(hours))
        self.minutes.set(str(minutes))

    def clear_work(self):
        self.hours.set("")
        self.minutes.set("")
        self.description.delete("1.0", "end")


class WorkLogApp(ttk.Frame):
    def __init__(self, root, service):
        super().__init__(root, padding=12)
        self.root = root
        self.service = service
        self.pack(fill="both", expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)
        ttk.Label(self, text="Panda WorkLog", font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        self.form = LogForm(self, service.projects, with_stopwatch=True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.form.grid(row=1, column=0, sticky="ew")
        actions = ttk.Frame(self)
        actions.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(actions, text="Add Log", command=self.add_log).pack(side="left")
        ttk.Button(actions, text="Show Logs", command=self.show_logs).pack(side="left", padx=8)
        ttk.Button(actions, text="Manage Projects", command=self.manage_projects).pack(side="left", padx=(0, 8))
        ttk.Label(actions, text="Dateを変更すると、その日の記録を表示します。", wraplength=260).pack(side="left", padx=4)
        self.day_label = ttk.Label(self)
        self.day_label.grid(row=3, column=0, sticky="w", pady=(0, 6))
        table = ttk.Frame(self)
        table.grid(row=4, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=("project", "time", "description"), show="headings", selectmode="browse")
        for name, title, width in (("project", "Project", 180), ("time", "Time", 200), ("description", "Description", 360)):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, minwidth=80, stretch=name != "time")
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        footer = ttk.Frame(self)
        footer.grid(row=5, column=0, sticky="ew", pady=(12, 0))
        self.total = ttk.Label(footer, font=("Segoe UI", 12, "bold"))
        self.total.pack(side="left")
        self.delete_button = ttk.Button(footer, text="Delete", command=self.delete_log, state="disabled")
        self.delete_button.pack(side="right")
        self.edit_button = ttk.Button(footer, text="Edit", command=self.edit_log, state="disabled")
        self.edit_button.pack(side="right", padx=8)
        self.status = ttk.Label(self, text=f"保存先: {service.storage.data_dir}", wraplength=760)
        self.status.grid(row=6, column=0, sticky="w", pady=(10, 0))
        self.tree.bind("<<TreeviewSelect>>", self.selection_changed)
        self.tree.bind("<Double-1>", lambda event: self.edit_log())
        self.form.date.trace_add("write", self.date_changed)
        self.form.date_entry.bind("<Return>", lambda event: self.show_logs())
        self.form.date_entry.bind("<FocusOut>", lambda event: self.date_changed())
        self.refresh(self.form.date.get())
        self.form.project_entry.focus_set()

    def selection_changed(self, event=None):
        state = "normal" if self.tree.selection() else "disabled"
        self.edit_button.configure(state=state)
        self.delete_button.configure(state=state)

    def date_changed(self, *args):
        try:
            selected_date = validate_date(self.form.date.get())
        except ValueError:
            self.tree.delete(*self.tree.get_children())
            self.day_label.configure(text="Dateを yyyy.mm.dd 形式で入力してください。")
            self.total.configure(text="Total: —")
            self.selection_changed()
            return
        self.refresh(selected_date)

    def refresh(self, selected_date):
        rows = self.service.for_date(selected_date)
        self.tree.delete(*self.tree.get_children())
        for index, log in rows:
            # Keep multiline descriptions in CSV; show one line in the table.
            self.tree.insert("", "end", iid=str(index), values=(
                log.project, format_time(log.minutes), log.description.replace("\r", " ").replace("\n", " / "),
            ))
        self.day_label.configure(text=f"Work Logs — {selected_date}")
        self.total.configure(text=format_total(sum(log.minutes for _, log in rows)))
        self.form.project_entry.configure(values=self.service.projects)
        self.selection_changed()

    def show_logs(self):
        try:
            self.refresh(validate_date(self.form.date.get()))
        except ValueError as exc:
            messagebox.showerror("入力を確認してください", str(exc), parent=self.root)

    def add_log(self):
        try:
            log = self.form.value()
            self.service.add(log)
        except (ValueError, StorageError) as exc:
            messagebox.showerror("記録できません", str(exc), parent=self.root)
            return
        self.form.date.set(log.date)
        self.form.project.set(log.project)
        self.form.clear_work()
        self.refresh(log.date)
        self.status.configure(text=f"保存しました。 保存先: {self.service.storage.data_dir}")

    def selected_index(self):
        selected = self.tree.selection()
        return int(selected[0]) if selected else None

    def manage_projects(self):
        ProjectDialog(self.root, self.service, self.projects_changed)

    def close(self):
        if self.form.stopwatch_panel.stopwatch.state in ("running", "paused"):
            if not messagebox.askyesno("Exit Panda WorkLog", "Stopwatch is running. Exit anyway?\n\n未確定の計測時間は破棄されます。", parent=self.root):
                return
        self.root.destroy()

    def projects_changed(self, old_name=None, new_name=None):
        if old_name is not None and self.form.project.get().strip() == old_name:
            self.form.project.set(new_name or "")
        self.form.project_entry.configure(values=self.service.projects)
        self.date_changed()

    def edit_log(self):
        index = self.selected_index()
        if index is None:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Work Log")
        dialog.transient(self.root)
        dialog.resizable(True, False)
        dialog.minsize(500, 300)
        form = LogForm(dialog, self.service.projects, self.service.logs[index])
        form.pack(fill="both", expand=True)

        def save():
            try:
                log = form.value()
                self.service.update(index, log)
            except (ValueError, StorageError) as exc:
                messagebox.showerror("保存できません", str(exc), parent=dialog)
                return
            dialog.destroy()
            self.form.date.set(log.date)
            self.refresh(log.date)
            self.status.configure(text=f"変更を保存しました。 保存先: {self.service.storage.data_dir}")

        buttons = ttk.Frame(dialog, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Save Changes", command=save).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right", padx=8)
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()
        form.project_entry.focus_set()

    def delete_log(self):
        index = self.selected_index()
        if index is None:
            return
        log = self.service.logs[index]
        if not messagebox.askyesno("Delete Work Log", f"Delete this work log?\n\n{log.date} / {log.project} / {log.minutes} min", parent=self.root):
            return
        try:
            self.service.delete(index)
        except StorageError as exc:
            messagebox.showerror("削除できません", str(exc), parent=self.root)
            return
        self.refresh(validate_date(self.form.date.get()))
        self.status.configure(text=f"削除しました。 保存先: {self.service.storage.data_dir}")


class ProjectDialog(tk.Toplevel):
    def __init__(self, parent, service, on_changed):
        super().__init__(parent)
        self.service = service
        self.on_changed = on_changed
        self.title("Manage Projects")
        self.transient(parent)
        self.geometry("520x400")
        self.minsize(450, 350)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="名前変更は既存ログにも反映します。\n削除は候補のみ削除し、ログは保持します。", padding=12).grid(row=0, column=0, columnspan=2, sticky="w")
        self.projects = tk.Listbox(self, exportselection=False)
        self.projects.grid(row=1, column=0, sticky="nsew", padx=(12, 0))
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.projects.yview)
        scroll.grid(row=1, column=1, sticky="ns", padx=(0, 12))
        self.projects.configure(yscrollcommand=scroll.set)
        self.name = tk.StringVar()
        ttk.Entry(self, textvariable=self.name).grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=12)
        buttons = ttk.Frame(self, padding=12)
        buttons.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.rename_button = ttk.Button(buttons, text="Rename", command=self.rename, state="disabled")
        self.rename_button.pack(side="left")
        self.delete_button = ttk.Button(buttons, text="Delete Project", command=self.delete, state="disabled")
        self.delete_button.pack(side="left", padx=8)
        ttk.Button(buttons, text="Close", command=self.destroy).pack(side="right")
        self.projects.bind("<<ListboxSelect>>", self.select)
        self.bind("<Escape>", lambda event: self.destroy())
        self.refresh()
        self.grab_set()

    def refresh(self):
        self.projects.delete(0, "end")
        for name in self.service.projects:
            self.projects.insert("end", name)
        self.name.set("")
        self.select()

    def selected(self):
        selection = self.projects.curselection()
        return self.projects.get(selection[0]) if selection else None

    def select(self, event=None):
        selected = self.selected()
        state = "normal" if selected is not None else "disabled"
        self.rename_button.configure(state=state)
        self.delete_button.configure(state=state)
        if selected is not None:
            self.name.set(selected)

    def rename(self):
        old = self.selected()
        if old is None:
            return
        try:
            new = self.service.rename_project(old, self.name.get())
        except (ValueError, StorageError) as exc:
            messagebox.showerror("変更できません", str(exc), parent=self)
            return
        self.on_changed(old, new)
        self.refresh()

    def delete(self):
        name = self.selected()
        if name is None or not messagebox.askyesno("Delete Project", f"Delete project suggestion '{name}'?\n\n既存の作業ログは削除しません。", parent=self):
            return
        try:
            self.service.delete_project(name)
        except (ValueError, StorageError) as exc:
            messagebox.showerror("削除できません", str(exc), parent=self)
            return
        self.on_changed(name, None)
        self.refresh()


def main():
    root = tk.Tk()
    root.title(f"Panda WorkLog v{__version__}")
    root.geometry("900x650")
    root.minsize(680, 540)
    if "vista" in ttk.Style(root).theme_names():
        ttk.Style(root).theme_use("vista")
    data_dir = Path(__file__).resolve().parents[2] / "data"
    try:
        service = WorkLogService(FileStorage(data_dir))
    except StorageError as exc:
        root.withdraw()
        messagebox.showerror(
            "データを読み込めません",
            f"{exc}\n\n元のファイルは変更していません。\nファイルをバックアップして内容・権限を確認し、再起動してください。",
            parent=root,
        )
        root.destroy()
        return
    WorkLogApp(root, service)
    root.mainloop()
