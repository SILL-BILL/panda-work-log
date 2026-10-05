"""Work log data and input validation, independent of the UI."""

from dataclasses import dataclass
from datetime import datetime
import re


def validate_date(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}", value):
        raise ValueError("Dateは yyyy.mm.dd 形式で入力してください。")
    try:
        datetime.strptime(value, "%Y.%m.%d")
    except ValueError as exc:
        raise ValueError("Dateに存在する日付を入力してください。") from exc
    return value


@dataclass(frozen=True)
class WorkLog:
    date: str
    project: str
    minutes: int
    description: str

    @classmethod
    def from_input(cls, date: str, project: str, minutes: str, description: str):
        date = validate_date(date)
        project = project.strip()
        if not project:
            raise ValueError("Projectを入力してください。")
        minutes = minutes.strip()
        if not re.fullmatch(r"[0-9]+", minutes):
            raise ValueError("Work Timeは正の整数（分）を入力してください。")
        try:
            amount = int(minutes)
        except ValueError as exc:
            raise ValueError("Work Timeの数値が大きすぎます。") from exc
        if amount <= 0:
            raise ValueError("Work Timeは1分以上を入力してください。")
        return cls(date, project, amount, description)


def format_total(minutes: int) -> str:
    hours, remainder = divmod(minutes, 60)
    return f"Total: {minutes} min ({hours}h {remainder}m)"
