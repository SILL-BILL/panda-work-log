"""Small application layer shared by the UI and tests."""

from dataclasses import replace

from .models import WorkLog, validate_date
from .storage import FileStorage


class WorkLogService:
    def __init__(self, storage: FileStorage):
        self.storage = storage
        self.logs = storage.load_logs()
        self.projects = storage.load_projects()
        if not storage.projects_path.exists():
            self.projects = list(dict.fromkeys(log.project for log in self.logs))

    def for_date(self, date: str) -> list[tuple[int, WorkLog]]:
        date = validate_date(date)
        return [(index, log) for index, log in enumerate(self.logs) if log.date == date]

    def _save(self, logs: list[WorkLog], projects: list[str]):
        # History can safely contain unused names if the following CSV write fails.
        # Commit in-memory state only once both file writes succeed.
        self.storage.save_projects(projects)
        self.storage.save_logs(logs)
        self.logs = logs
        self.projects = projects

    def add(self, log: WorkLog):
        self._save(self.logs + [log], list(dict.fromkeys(self.projects + [log.project])))

    def update(self, index: int, log: WorkLog):
        logs = self.logs.copy()
        logs[index] = log
        self._save(logs, list(dict.fromkeys(self.projects + [log.project])))

    def delete(self, index: int):
        logs = self.logs.copy()
        del logs[index]
        self._save(logs, self.projects.copy())

    def rename_project(self, old_name: str, new_name: str) -> str:
        if old_name not in self.projects:
            raise ValueError("変更するProjectを選択してください。")
        new_name = new_name.strip()
        if not new_name:
            raise ValueError("Projectを入力してください。")
        if new_name == old_name:
            return new_name
        if new_name in self.projects:
            raise ValueError("同じ名前のProjectが登録されています。")
        projects = [new_name if name == old_name else name for name in self.projects]
        logs = [replace(log, project=new_name) if log.project == old_name else log for log in self.logs]
        self._save(logs, projects)
        return new_name

    def delete_project(self, name: str):
        if name not in self.projects:
            raise ValueError("削除するProjectを選択してください。")
        projects = [project for project in self.projects if project != name]
        self.storage.save_projects(projects)
        self.projects = projects
