"""UTF-8 CSV/JSON persistence. Never silently discard unreadable data."""

import csv
import json
import os
from pathlib import Path
import tempfile
from typing import Callable, TextIO

from .models import WorkLog


class StorageError(Exception):
    """A readable persistence failure for the UI."""


class FileStorage:
    FIELDS = ["date", "project", "minutes", "description"]

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.logs_path = self.data_dir / "logs.csv"
        self.projects_path = self.data_dir / "projects.json"

    def load_logs(self) -> list[WorkLog]:
        try:
            with self.logs_path.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, strict=True)
                if reader.fieldnames != self.FIELDS:
                    raise ValueError("CSVヘッダーは date,project,minutes,description が必要です。")
                logs = []
                for row in reader:
                    if None in row or any(value is None for value in row.values()):
                        raise ValueError(f"CSVの{reader.line_num}行目の列数が不正です。")
                    try:
                        logs.append(WorkLog.from_input(**row))
                    except ValueError as exc:
                        raise ValueError(f"CSVの{reader.line_num}行目: {exc}") from exc
                return logs
        except FileNotFoundError:
            return []
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            raise StorageError(f"{self.logs_path} を読み込めません。\n{exc}") from exc

    def load_projects(self) -> list[str]:
        try:
            with self.projects_path.open("r", encoding="utf-8-sig") as stream:
                data = json.load(stream)
            if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
                raise ValueError('JSONは {"projects": [案件名, ...]} 形式が必要です。')
            projects = data["projects"]
            if any(not isinstance(name, str) or not name.strip() for name in projects):
                raise ValueError("案件名は空でない文字列である必要があります。")
            return list(dict.fromkeys(name.strip() for name in projects))
        except FileNotFoundError:
            return []
        except (OSError, UnicodeError, ValueError) as exc:
            raise StorageError(f"{self.projects_path} を読み込めません。\n{exc}") from exc

    def _write(self, path: Path, encoding: str, write: Callable[[TextIO], None]):
        temporary = None
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", encoding=encoding, newline="", dir=self.data_dir,
                prefix=f".{path.name}.", suffix=".tmp", delete=False,
            ) as stream:
                temporary = Path(stream.name)
                write(stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            raise StorageError(f"{path} に保存できません。\n{exc}") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def save_logs(self, logs: list[WorkLog]):
        def write(stream):
            writer = csv.writer(stream)
            writer.writerow(self.FIELDS)
            writer.writerows((log.date, log.project, log.minutes, log.description) for log in logs)
        self._write(self.logs_path, "utf-8-sig", write)

    def save_projects(self, projects: list[str]):
        self._write(self.projects_path, "utf-8", lambda stream: json.dump(
            {"projects": projects}, stream, ensure_ascii=False, indent=2,
        ))
