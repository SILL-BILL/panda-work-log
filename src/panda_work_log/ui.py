"""Tkinter/ttk desktop UI."""

from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from .models import WorkLog, format_total, validate_date
from .service import WorkLogService
from .storage import FileStorage, StorageError


class LogForm(ttk.Frame):
    def __init__(self, parent, projects, log=None):
        super().__init__(parent, padding=12)
        self.columnconfigure(1, weight=1)
        self.date = tk.StringVar(value=log.date if log else date.today().strftime("%Y.%m.%d"))
        self.project = tk.StringVar(value=log.project if log else "")
        self.minutes = tk.StringVar(value=str(log.minutes) if log else "")
        ttk.Label(self, text="Date").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=5)
        self.date_entry = ttk.Entry(self, textvariable=self.date, width=16)
        self.date_entry.grid(row=0, column=1, sticky="w", pady=5)
        ttk.Label(self, text="yyyy.mm.dd").grid(row=0, column=2, padx=8)
        ttk.Label(self, text="Project").grid(row=1, column=0, sticky="w", pady=5)
        self.project_entry = ttk.Combobox(self, textvariable=self.project, values=projects)
        self.project_entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=5)
        ttk.Label(self, text="Work Time").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(self, textvariable=self.minutes, width=16).grid(row=2, column=1, sticky="w", pady=5)
        ttk.Label(self, text="min").grid(row=2, column=2, padx=8)
        ttk.Label(self, text="Description").grid(row=3, column=0, sticky="nw", pady=5)
        self.description = tk.Text(self, height=4, wrap="word", font="TkDefaultFont", undo=True)
        self.description.grid(row=3, column=1, columnspan=2, sticky="ew", pady=5)
        if log:
            self.description.insert("1.0", log.description)

    def value(self):
        return WorkLog.from_input(
            self.date.get(), self.project.get(), self.minutes.get(),
            self.description.get("1.0", "end-1c"),
        )

    def clear_work(self):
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
        self.form = LogForm(self, service.projects)
        self.form.grid(row=1, column=0, sticky="ew")
        actions = ttk.Frame(self)
        actions.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(actions, text="Add Log", command=self.add_log).pack(side="left")
        ttk.Button(actions, text="Show Logs", command=self.show_logs).pack(side="left", padx=8)
        ttk.Label(actions, text="Dateを変更すると、その日の記録を表示します。").pack(side="left", padx=4)
        self.day_label = ttk.Label(self)
        self.day_label.grid(row=3, column=0, sticky="w", pady=(0, 6))
        table = ttk.Frame(self)
        table.grid(row=4, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=("project", "time", "description"), show="headings", selectmode="browse")
        for name, title, width in (("project", "Project", 210), ("time", "Time", 110), ("description", "Description", 420)):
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
                log.project, f"{log.minutes} min", log.description.replace("\r", " ").replace("\n", " / "),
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


def main():
    root = tk.Tk()
    root.title("Panda WorkLog v0.1.0")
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
