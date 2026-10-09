[**English**](README.md) | [日本語](README_JP.md)

# Panda WorkLog v0.2.0 Preview

An offline work time logging tool for Windows. Enter the date, project, minutes, and description when you finish a task, then view the logs and total time for a selected date. No external server or account is required.

This Preview version is intended for practical testing before the first stable release.

## Main Features

- Automatic current date input and work logs with a date, project, minutes, and free-form description
- Saved project history and selectable suggestions
- Project management: rename projects across existing logs and remove suggestions without deleting logs
- Stopwatch input assistance with Start, Pause / Resume, Stop, and Reset
- Log list and total time for a selected date, in minutes and hours
- Edit existing logs and delete them with a confirmation dialog
- Local CSV storage and JSON project history with Japanese text support
- Windows launcher

## Requirements and Startup

- Windows and Python 3.10 or later with Tkinter, normally included with Python for Windows
- GUI: Tkinter / ttk from the Python standard library
- No additional Python packages required. No `pip install` step is needed.

In PowerShell, run this command from the extracted repository folder:

```powershell
py -3 run.py
```

Alternatively, double-click `launch.cmd`. If Python is available through the `python` command, `python run.py` also works. Use `py -3 -m tkinter` to check that Tkinter is available.

## Usage

1. Date defaults to the current date on your PC. You can change it using the `yyyy.mm.dd` format.
2. Type a new project name into Project or select a previously used project.
3. Enter Work Time using hours and minutes, such as `1 h 30 min`. Hours must be an integer of 0 or more, and minutes must be an integer from 0 to 59. Empty fields count as 0; a total of 0 minutes is invalid. You can fill in either field alone.
4. Enter the work description and click `Add Log`. Description may be empty or span multiple lines.
5. After saving, the list, total, and project suggestions update. Date and Project remain; hours, minutes, and description are cleared.
6. Changing Date to a valid date displays that day's logs. You can also click `Show Logs` or press Enter in the date field.
7. Select a row and click `Edit`, or double-click it, to edit all four fields. Stored total minutes are restored as hours and minutes (90 minutes becomes `1 h 30 min`). Click `Save Changes` to save. If you change the date, the list switches to the new date.
8. Select a row and click `Delete` to open a confirmation dialog. The log is deleted only if you confirm.

Time is shown as `1 h 30 min (1.5h)`, and the total as `Total: 7h 30m (7.5h)` for 450 minutes. Decimal hours are calculated from total minutes and rounded to at most two decimal places without trailing zeros. Open the edit dialog to read long descriptions. Multiline descriptions are displayed with ` / ` separators in the list.

### Project Management

Click `Manage Projects`, select a project, and enter its new name before clicking `Rename`. The suggestion and every existing log with an exactly matching project name are updated. Empty names and duplicates are rejected.

`Delete Project` asks for confirmation and removes only the suggestion; existing logs are preserved. Deleted suggestions stay deleted across restarts. Saving a new or edited log with that project name adds the suggestion again. New projects can still be entered directly in the main form.

### Stopwatch

The stopwatch next to Work Time starts at `00:00:00` and displays `HH:MM:SS`. `Start` begins a new measurement. `Pause` freezes elapsed time and becomes `Resume`; resuming continues the accumulated time without including the break. `Stop` works while running or paused and copies the result into the hours/minutes fields, rounding seconds to the nearest minute (29 seconds or less down, 30 seconds or more up). For example, `01:37:42` becomes `1 h 38 min`.

`Reset` clears only the stopwatch; it leaves Work Time unchanged. Stopping does not save a log: review the fields and click `Add Log`. Measurements shorter than 30 seconds round to 0 and must be adjusted to a positive duration before saving. Manual Work Time input remains available.

Closing the app while the stopwatch is running or paused asks for confirmation. Confirming discards the uncommitted measurement; canceling returns to the app. Stopwatch state is not persisted. Time is measured with `time.monotonic()` and the UI updates through Tkinter `after()`, without a separate thread.

## File Structure

```text
panda-work-log/
├─ run.py                     # Entry point
├─ launch.cmd                 # Windows launcher
├─ src/panda_work_log/
│  ├─ __init__.py              # Version
│  ├─ models.py                # Data, validation, and total formatting
│  ├─ storage.py               # CSV / JSON persistence
│  ├─ service.py               # Add, edit, delete, and date filtering
│  ├─ stopwatch.py             # Monotonic elapsed time and rounding
│  └─ ui.py                    # Tkinter UI
├─ data/                      # Personal data, excluded from Git
│  ├─ logs.csv                # Created on the first saved log
│  └─ projects.json           # Created on the first saved log
├─ tests/                     # Standard unittest tests
├─ README.md
├─ README_JP.md
├─ LICENSE                    # MIT, existing license
├─ requirements.txt           # No additional dependencies
└─ .gitignore
```

## Stored Data

Data is saved in **`data/` at the repository root**, regardless of the working directory used to launch the app. Place the app in a writable folder. User data is stored separately from the program.

`logs.csv` uses UTF-8 with a BOM to preserve Japanese text and help Excel recognize the encoding. Its `minutes` column stores total minutes: `1 h 30 min` is saved as `90`. Descriptions containing newlines, commas, or quotation marks are properly quoted.

```csv
date,project,minutes,description
2026.10.05,Panda WorkLog,45,初期仕様作成
2026.10.05,広告動画案件,90,モーション修正
```

`projects.json` uses UTF-8. Project names are trimmed and stored without duplicates. Deleting a work log or editing its project field does not remove old suggestions; use Project Management to remove them. An existing JSON file is authoritative for suggestions. If JSON is missing, project names from CSV are recovered as suggestions.

```json
{
  "projects": ["Panda WorkLog", "広告動画案件"]
}
```

To back up your data, close the app and copy the `data/` folder.

## Error Handling

- Empty projects, invalid dates, nonnumeric, negative, or fractional time values, minutes above 59, and a total of 0 minutes are reported in a dialog and are not saved. Empty time fields count as 0.
- Missing CSV / JSON files are handled normally on first startup.
- If loading fails, the app reports the cause and file path, then exits without changing the original data. Back up the files, check their contents, encoding, and permissions, then restart.
- Files are saved to temporary files and replaced after writing completes. A failed CSV save preserves the original logs and input. If Excel has locked the CSV file, close it and try again.

## Tests

```powershell
py -3 -m unittest discover -s tests -v
```

All 29 tests pass on Windows / Python 3.11.9 / Tk 8.6. UI tests use temporary folders and hidden Tk windows; they do not modify your personal `data/` files. Time input tests include conversion, blank fields, invalid values, and restoration of hours and minutes when editing. Additional tests cover decimal time formatting, project rename/delete persistence, stopwatch pause/resume accumulation, rounding, input transfer, reset, and exit confirmation.

Coverage includes first startup, current date, input validation, persistence and reload of Japanese text, emoji, newlines, commas, and quotation marks, project deduplication, date filtering and totals, individual editing and deletion of identical logs, date changes during editing, delete cancellation and confirmation, persistence across restarts, protection of malformed CSV / JSON, and preservation of data and input on save failure.

## Known Limitations

- A Python runtime is required. No packaged executable is included.
- Run only one instance of the app. Multiple simultaneous instances and direct CSV editing while the app is running are not supported. Close the app before making external changes and restart afterward.
- Each CSV / JSON file is replaced from a temporary file, but the two files are not saved as a single transaction. If the JSON save succeeds and the CSV save fails, an unsaved log's project name may remain in history. The log is not reported as successfully saved.
- The entire CSV is loaded and rewritten on changes. This is intended for small everyday logs.
- Project names are case-sensitive. Renaming to an existing suggestion is rejected; merging projects is not supported.
- The stopwatch is input assistance only; it does not automatically register logs or restore measurements after restarting.
- Analysis, graphs, Client / Category management, and cloud sync are not implemented.

## License

[MIT License](LICENSE).

## Documentation Updates

Update `README.md` and `README_JP.md` together whenever behavior or instructions change.
