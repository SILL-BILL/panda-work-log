"""Small application layer shared by the UI and tests."""

from .models import WorkLog, validate_date
from .storage import FileStorage


class WorkLogService:
    def __init__(self, storage: FileStorage):
        self.storage = storage
        self.logs = storage.load_logs()
        self.projects = list(dict.fromkeys(
            storage.load_projects() + [log.project for log in self.logs]
        ))

    def for_date(self, date: str) -> list[tuple[int, WorkLog]]:
        date = validate_date(date)
        return [(index, log) for index, log in enumerate(self.logs) if log.date == date]

    def _save(self, logs: list[WorkLog]):
        projects = list(dict.fromkeys(self.projects + [log.project for log in logs]))
        # History can safely contain unused names if the following CSV write fails.
        # Commit in-memory state only once both file writes succeed.
        self.storage.save_projects(projects)
        self.storage.save_logs(logs)
        self.logs = logs
        self.projects = projects

    def add(self, log: WorkLog):
        self._save(self.logs + [log])

    def update(self, index: int, log: WorkLog):
        logs = self.logs.copy()
        logs[index] = log
        self._save(logs)

    def delete(self, index: int):
        logs = self.logs.copy()
        del logs[index]
        self._save(logs)
