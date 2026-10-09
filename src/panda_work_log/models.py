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


def duration_to_minutes(hours: str, minutes: str) -> int:
    """Validate the h/min form and return the CSV's total minutes."""
    values = []
    for value, label in ((hours, "Hours"), (minutes, "Minutes")):
        value = value.strip() or "0"
        if not re.fullmatch(r"[0-9]+", value):
            raise ValueError(f"{label}は0以上の整数を入力してください。")
        try:
            values.append(int(value))
        except ValueError as exc:
            raise ValueError(f"{label}の数値が大きすぎます。") from exc
    hours_value, minutes_value = values
    if minutes_value > 59:
        raise ValueError("Minutesは0～59の整数を入力してください。")
    total = hours_value * 60 + minutes_value
    if total == 0:
        raise ValueError("Work Timeは1分以上を入力してください。")
    return total


def split_minutes(minutes: int) -> tuple[int, int]:
    return divmod(minutes, 60)


def decimal_hours(minutes: int) -> str:
    # Round to hundredths using integers, avoiding float precision/overflow.
    hundredths = (minutes * 100 + 30) // 60
    hours, fraction = divmod(hundredths, 100)
    return f"{hours}.{fraction:02d}".rstrip("0").rstrip(".")


def format_time(minutes: int) -> str:
    hours, remainder = split_minutes(minutes)
    return f"{hours} h {remainder} min ({decimal_hours(minutes)}h)"


def format_total(minutes: int) -> str:
    hours, remainder = split_minutes(minutes)
    return f"Total: {hours}h {remainder}m ({decimal_hours(minutes)}h)"
