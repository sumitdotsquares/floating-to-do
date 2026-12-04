# Floating To-Do — Project Specification

**Status:** Proof of concept  
**Platform:** Windows desktop  
**Last aligned with code:** 4 Dec 2026

## 1. Purpose

Floating To-Do is a small always-on-top task list that stays on screen while the user works in other applications. A task can be typed, or created from a full-screen capture with optional OCR text. Tasks persist on the local machine.

A Google Apps Script web app is included so the same task list can be stored in a Google Sheet. That sheet contract is specified below. The desktop app does not call it yet.

## 2. Users and environment

| Item | Requirement |
| --- | --- |
| User | One person on their own Windows PC |
| OS | Windows 10 or later |
| Runtime | Python 3 with Tkinter (stdlib), or a packaged `FloatingTodo.exe` |
| Optional | Tesseract OCR at `C:\Program Files\Tesseract-OCR\tesseract.exe` for screenshot text |
| Optional | A Google Sheet with the Apps Script in `GoogleSheet_Code.gs` deployed as a web app |

The product is single-user. There is no login, no multi-device identity, and no shared editing beyond whatever access the Google Sheet itself has.

## 3. Goals

1. Keep a task list visible above other windows without a normal title bar.
2. Add, edit, complete, and delete tasks with the keyboard and a few clicks.
3. Attach a screenshot to the next task, and pre-fill the task text from OCR when Tesseract is installed.
4. Save the list automatically on every change.
5. Provide a sheet-shaped backup/sync contract (Apps Script) that a later client can call.

## 4. Out of scope

- Accounts, passwords, or per-user auth on the web app
- Reminders, due dates, priorities, projects, or tags
- Partial sheet updates, conflict merge, or multi-writer sync
- Cloud storage of screenshot image bytes (only a local file path is stored)
- macOS and Linux builds (file-open has fallbacks; the window, setup, and OCR path are Windows)
- Editing tasks inside the Google Sheet as a supported workflow, except that a blank ID on a hand-typed row is filled in on the next read

## 5. Desktop application

Source: `floating_todo.py`. Entry point: `FloatingTodo()`.

### 5.1 Window

- Borderless (`overrideredirect`), always on top, about 94% opacity.
- Default size 320×460, placed near the top-right of the primary screen (24 px from the right edge, 80 px from the top).
- Header drag moves the window. Footer grip resizes it. Minimum size is 240×200.
- Minimize (`—`) collapses the window to the 38 px header and restores the previous size. Close (`✕`) quits the process.
- Global hotkey `Ctrl+Shift+S` starts a capture while the window has bindings (Tk `bind_all`).

### 5.2 Task list

Empty state copy: “Koi task nahi” plus a prompt to type a task or capture the screen.

Pending tasks render above completed tasks. The header shows the pending count. Each row shows:

- A checkbox
- Task text (wraps; double-click edits in place)
- Created time as `DD Mon, HH:MM AM/PM`
- A screenshot icon when `shot` is set; click opens the file with the OS default app
- A Remove button only when the task is done

Completed rows use strikethrough and muted text.

| Action | Behavior |
| --- | --- |
| Add | Entry + Enter, or the ＋ button. Blank text is ignored unless a screenshot is pending. A screenshot with no text becomes `Screenshot task` plus the current time. |
| Toggle | Checkbox flips `done` and re-renders. |
| Edit | Double-click the label. Enter saves a non-empty value. Escape cancels. |
| Remove | Deletes that task. Shown only for completed tasks. |
| Clear completed | Footer control `Completed hatao (N)` deletes every task with `done: true`. Hidden when none are done. |

Every add, toggle, edit, remove, and clear writes the full list to disk, then re-renders.

### 5.3 Screenshot and OCR

1. Hide the floating window.
2. After 350 ms, grab all screens (`ImageGrab.grab(all_screens=True)`).
3. Save PNG to `%USERPROFILE%\FloatingTodo\screenshots\shot_YYYYMMDD_HHMMSS.png`.
4. Store that path as the pending attachment for the next add. It is not a task until the user confirms.
5. If `pytesseract` imports and Tesseract runs, put the first OCR line longer than 3 characters (max 80 characters) into the entry.
6. Show the window again, force it topmost, expand it if collapsed, and focus the entry.

If Pillow is missing, the hint tells the user to `pip install pillow` and no capture runs. OCR failure is ignored; the screenshot still attaches.

### 5.4 Local persistence

| Path | Role |
| --- | --- |
| `%USERPROFILE%\FloatingTodo\` | App data directory, created on startup |
| `%USERPROFILE%\FloatingTodo\tasks.json` | Full task list |
| `%USERPROFILE%\FloatingTodo\screenshots\` | PNG captures |

`tasks.json` is a JSON array. Read failure (missing file or bad JSON) yields an empty list. Write is a full replace, UTF-8, indented.

Local task object:

| Field | Type | Rules |
| --- | --- | --- |
| `id` | string | First 8 hex chars of a UUID4. Unique within the file in normal use; uniqueness is not rechecked. |
| `text` | string | Required on add. Trimmed. |
| `done` | boolean | Default `false`. |
| `created` | string | Local `datetime.isoformat(timespec="seconds")` at add time. No timezone suffix. |
| `shot` | string or null | Absolute PNG path, or `null` when no capture is pending. |

The desktop file does not store a `completed` timestamp. The sheet contract does.

### 5.5 Distribution

| Artifact | What it does |
| --- | --- |
| `Setup.bat` | Installs Pillow, copies `FloatingTodo.pyw` into `%USERPROFILE%\FloatingTodo\`, creates a Desktop shortcut via `pythonw.exe`, optionally a Startup shortcut, then launches the app. |
| `build_exe.bat` | `pip install pillow pyinstaller pytesseract`, then PyInstaller `--onefile --noconsole --name FloatingTodo`. Output: `dist\FloatingTodo.exe`. |

`Setup.bat` expects a file named `FloatingTodo.pyw` next to the script. The repository currently ships `floating_todo.py` only, so setup copy fails until that filename exists.

## 6. Google Sheet contract

Source: `GoogleSheet_Code.gs`. Deployed as a web app (URL recorded in `README.md`). Execute as the sheet owner; the script uses the active spreadsheet.

### 6.1 Sheet layout

Sheet name: `Tasks`. Created if missing. Row 1 is a frozen header.

| Column | Header | Values |
| --- | --- | --- |
| A | ID | String. Blank IDs on read are replaced with 8 chars of `Utilities.getUuid()`. |
| B | Task | Display text. Rows with an empty task are skipped on read. |
| C | Status | `Pending` or `Done`. Dropdown validation on write. |
| D | Created | String timestamp from the client. |
| E | Completed | String timestamp from the client. Cleared or empty when not completed. |
| F | Screenshot (PC path) | Local Windows path. The sheet does not store image bytes. |

Done rows are styled with strikethrough and gray text. All value columns are stored as plain text (`@`) so IDs are not coerced to numbers.

### 6.2 `GET`

Reads the sheet under a script lock (wait up to 20 seconds).

Success:

```json
{
  "ok": true,
  "tasks": [
    {
      "id": "a1b2c3d4",
      "text": "Buy milk",
      "done": false,
      "created": "2026-12-04T11:06:00",
      "completed": "",
      "shot": ""
    }
  ],
  "url": "https://docs.google.com/spreadsheets/d/..."
}
```

`done` is true only when Status trims and lowercases to `done`.

Failure: `{ "ok": false, "error": "<message>" }` with HTTP 200 and `Content-Type: application/json`. Apps Script web apps do not use REST status codes for these errors.

### 6.3 `POST`

Body: `{ "tasks": [ ... ] }`. Each item uses the same fields as the GET task, with `done` boolean. `created`, `completed`, and `shot` may be omitted and are stored as empty strings.

Write semantics are **full replace**:

1. Take the script lock.
2. Clear every data row (content, validation, strikethrough, font color).
3. Write the posted array in order, starting at row 2.
4. Apply the Pending/Done dropdown on column C.
5. Style done rows.

Response: `{ "ok": true, "count": <n> }` or `{ "ok": false, "error": "<message>" }`.

An empty `tasks` array clears the sheet body and leaves the header. There is no merge. The last successful POST wins. Two clients posting together can drop each other's rows; the lock only serializes script execution.

### 6.4 Mapping between local file and sheet

| Local `tasks.json` | Sheet / JSON API |
| --- | --- |
| `id` | `id` / column A |
| `text` | `text` / column B |
| `done` | `done` ↔ Status `Done` or `Pending` |
| `created` | `created` / column D |
| *(not stored)* | `completed` / column E |
| `shot` | `shot` / column F |

A future sync client should:

- POST the full local list after each local mutation, filling `completed` when a task transitions to done and clearing it when it returns to pending.
- GET on startup and replace local state, or define a single winner (local or sheet) before writing. The POC does not define a merge.
- Treat `shot` as a path valid only on the PC that captured it.

The desktop app does not perform these calls today.

## 7. Non-functional requirements

| Topic | Requirement |
| --- | --- |
| Startup | Show the window and the last saved list. No network call required. |
| Durability | Each successful mutation rewrites `tasks.json` before the next paint. A crash can lose only the in-progress edit that was not committed. |
| Privacy | Screenshots stay on disk under the user profile. OCR runs locally. The sheet stores paths, not images. |
| Concurrency | One desktop process assumed. The sheet writer uses `LockService` only. |
| Security | The web app URL is a bearer capability. Anyone who has it can read and replace the task list. Do not treat the deployment as a private API. |
| Accessibility | Not specified. The window is mouse-first; Enter, Escape, and Ctrl+Shift+S are the only keyboard paths. |

## 8. Acceptance criteria (current POC)

1. Launching `floating_todo.py` opens a borderless, topmost window.
2. Typing text and pressing Enter adds a pending task, updates the header count, and creates `tasks.json`.
3. Restarting the app shows the same tasks.
4. Checking a task moves it below pending tasks, strikes it through, and shows Remove.
5. Double-click edits text; Enter persists the new text; Escape leaves the previous text.
6. 📷 hides the window, writes a PNG, and keeps that file linked after the task is added. The 🖼 control opens the PNG.
7. With Tesseract installed, the entry is prefilled from the first usable OCR line.
8. Clear completed removes only done tasks.
9. `GET` on the deployed web app returns `{ ok: true, tasks, url }` for the `Tasks` sheet.
10. `POST` of `{ "tasks": [...] }` replaces sheet data rows and echoes `count`.

## 9. Follow-ups (not in this POC)

1. Point `Setup.bat` at `floating_todo.py` (or ship `FloatingTodo.pyw`).
2. Add a sheet sync client: load on startup, POST after save, and record `completed`.
3. Decide conflict policy before two writers share one sheet.
4. Restrict the web app (shared secret header, or a private deployment) if the URL must not be public.
5. Replace `README.md` deployment notes with run instructions once sync is real. The deployment URL can stay in a local config file that is not the spec.
