"""
Floating To-Do (Windows)
- Screen par hamesha upar float karti hai (always-on-top), header pakad ke kahin bhi drag karo
- Task add karo (type karke Enter)
- 📷 se screen capture hota hai -> screenshot task ke saath attach ho jata hai
  (agar Tesseract OCR install hai to screen ka text task box mein khud aa jata hai)
- Task tick karo -> "Remove" button aata hai; ya footer se saare completed ek saath hatao
- Sab kuch apne aap save hota hai:  C:\\Users\\<aap>\\FloatingTodo\\tasks.json
"""
import json
import os
import sys
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont

try:
    from PIL import ImageGrab
except ImportError:
    ImageGrab = None

try:
    import pytesseract
    # Windows par default Tesseract path
    _tess = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if _tess.exists():
        pytesseract.pytesseract.tesseract_cmd = str(_tess)
except ImportError:
    pytesseract = None

APP_DIR = Path.home() / "FloatingTodo"
SHOT_DIR = APP_DIR / "screenshots"
DATA_FILE = APP_DIR / "tasks.json"
APP_DIR.mkdir(exist_ok=True)
SHOT_DIR.mkdir(exist_ok=True)

# Colors
BG = "#1e1f26"
HEADER = "#2b2d38"
ROW = "#262833"
ROW_DONE = "#20222a"
TEXT = "#e8e8ee"
MUTED = "#8a8da0"
ACCENT = "#7c6cff"
GREEN = "#3ecf8e"
RED = "#ff5c6c"


def open_file(path):
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


class FloatingTodo:
    def __init__(self):
        self.tasks = self.load()
        self.pending_shot = None
        self.collapsed = False
        self.width, self.height = 320, 460

        self.root = tk.Tk()
        self.root.title("Floating To-Do")
        self.root.overrideredirect(True)          # border-less floating window
        self.root.attributes("-topmost", True)    # hamesha sabse upar
        self.root.attributes("-alpha", 0.94)
        self.root.configure(bg=BG)
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"{self.width}x{self.height}+{sw - self.width - 24}+80")

        self.f_title = tkfont.Font(family="Segoe UI", size=11, weight="bold")
        self.f_text = tkfont.Font(family="Segoe UI", size=10)
        self.f_done = tkfont.Font(family="Segoe UI", size=10, overstrike=1)
        self.f_small = tkfont.Font(family="Segoe UI", size=8)

        self.build_ui()
        self.render()
        self.root.bind_all("<Control-Shift-S>", lambda e: self.capture())
        self.root.mainloop()

    # ---------- data ----------
    def load(self):
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []

    def save(self):
        DATA_FILE.write_text(json.dumps(self.tasks, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---------- UI ----------
    def build_ui(self):
        # Header (drag handle)
        self.header = tk.Frame(self.root, bg=HEADER, height=38)
        self.header.pack(fill="x")
        self.title_lbl = tk.Label(self.header, text="📌 To-Do", bg=HEADER, fg=TEXT, font=self.f_title)
        self.title_lbl.pack(side="left", padx=10, pady=6)

        for txt, cmd, tip_color in (("✕", self.root.destroy, RED),
                                    ("—", self.toggle_collapse, TEXT),
                                    ("📷", self.capture, TEXT)):
            b = tk.Label(self.header, text=txt, bg=HEADER, fg=tip_color, font=self.f_title, cursor="hand2", padx=8)
            b.pack(side="right")
            b.bind("<Button-1>", lambda e, c=cmd: c())

        for w in (self.header, self.title_lbl):
            w.bind("<Button-1>", self.start_drag)
            w.bind("<B1-Motion>", self.do_drag)

        # Body
        self.body = tk.Frame(self.root, bg=BG)
        self.body.pack(fill="both", expand=True)

        entry_wrap = tk.Frame(self.body, bg=BG)
        entry_wrap.pack(fill="x", padx=10, pady=(10, 4))
        self.entry = tk.Entry(entry_wrap, bg=ROW, fg=TEXT, insertbackground=TEXT, relief="flat", font=self.f_text)
        self.entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 6))
        self.entry.bind("<Return>", lambda e: self.add_task())
        add_btn = tk.Label(entry_wrap, text="＋", bg=ACCENT, fg="white", font=self.f_title, padx=10, cursor="hand2")
        add_btn.pack(side="right", fill="y")
        add_btn.bind("<Button-1>", lambda e: self.add_task())

        self.hint = tk.Label(self.body, text="", bg=BG, fg=GREEN, font=self.f_small, anchor="w")
        self.hint.pack(fill="x", padx=12)

        # Scrollable task list
        list_wrap = tk.Frame(self.body, bg=BG)
        list_wrap.pack(fill="both", expand=True, padx=10, pady=4)
        self.canvas = tk.Canvas(list_wrap, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.list_frame = tk.Frame(self.canvas, bg=BG)
        self.win_id = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.list_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win_id, width=e.width))
        self.root.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))

        # Footer
        footer = tk.Frame(self.body, bg=BG)
        footer.pack(fill="x", padx=10, pady=(2, 6))
        self.clear_btn = tk.Label(footer, text="", bg=BG, fg=MUTED, font=self.f_small, cursor="hand2")
        self.clear_btn.pack(side="left")
        self.clear_btn.bind("<Button-1>", lambda e: self.clear_completed())
        grip = tk.Label(footer, text="◢", bg=BG, fg=MUTED, cursor="size_nw_se")
        grip.pack(side="right")
        grip.bind("<Button-1>", self.start_resize)
        grip.bind("<B1-Motion>", self.do_resize)

    def render(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.tasks:
            tk.Label(self.list_frame, text="Koi task nahi 🎉\nUpar likho ya 📷 se screen capture karo",
                     bg=BG, fg=MUTED, font=self.f_small, justify="center").pack(pady=30)

        # Pending pehle, completed neeche
        ordered = [t for t in self.tasks if not t["done"]] + [t for t in self.tasks if t["done"]]
        for t in ordered:
            self.make_row(t)

        pending = sum(not t["done"] for t in self.tasks)
        done = len(self.tasks) - pending
        self.title_lbl.config(text=f"📌 To-Do  ({pending})")
        self.clear_btn.config(text=f"🗑 Completed hatao ({done})" if done else "")

    def make_row(self, t):
        bg = ROW_DONE if t["done"] else ROW
        row = tk.Frame(self.list_frame, bg=bg)
        row.pack(fill="x", pady=3)

        var = tk.BooleanVar(value=t["done"])
        cb = tk.Checkbutton(row, variable=var, bg=bg, activebackground=bg, selectcolor=HEADER,
                            fg=GREEN, relief="flat", command=lambda: self.toggle(t["id"]))
        cb.pack(side="left", padx=(4, 0), pady=6, anchor="n")

        mid = tk.Frame(row, bg=bg)
        mid.pack(side="left", fill="x", expand=True, pady=6)
        lbl = tk.Label(mid, text=t["text"], bg=bg, fg=MUTED if t["done"] else TEXT,
                       font=self.f_done if t["done"] else self.f_text,
                       wraplength=self.width - 130, justify="left", anchor="w")
        lbl.pack(fill="x")
        lbl.bind("<Double-Button-1>", lambda e: self.edit(t["id"], lbl, mid))
        meta = datetime.fromisoformat(t["created"]).strftime("%d %b, %I:%M %p")
        tk.Label(mid, text=meta, bg=bg, fg=MUTED, font=self.f_small, anchor="w").pack(fill="x")

        if t["done"]:
            rm = tk.Label(row, text="Remove", bg=RED, fg="white", font=self.f_small, padx=6, pady=2, cursor="hand2")
            rm.pack(side="right", padx=6, pady=6, anchor="n")
            rm.bind("<Button-1>", lambda e: self.remove(t["id"]))

        if t.get("shot"):
            s = tk.Label(row, text="🖼", bg=bg, fg=TEXT, cursor="hand2")
            s.pack(side="right", padx=4, pady=6, anchor="n")
            s.bind("<Button-1>", lambda e: open_file(t["shot"]))

    # ---------- actions ----------
    def add_task(self):
        text = self.entry.get().strip()
        if not text and not self.pending_shot:
            return
        if not text:
            text = "Screenshot task " + datetime.now().strftime("%I:%M %p")
        self.tasks.append({"id": uuid.uuid4().hex[:8], "text": text, "done": False,
                           "created": datetime.now().isoformat(timespec="seconds"),
                           "shot": self.pending_shot})
        self.pending_shot = None
        self.hint.config(text="")
        self.entry.delete(0, "end")
        self.save()
        self.render()

    def toggle(self, tid):
        for t in self.tasks:
            if t["id"] == tid:
                t["done"] = not t["done"]
        self.save()
        self.render()

    def remove(self, tid):
        self.tasks = [t for t in self.tasks if t["id"] != tid]
        self.save()
        self.render()

    def clear_completed(self):
        self.tasks = [t for t in self.tasks if not t["done"]]
        self.save()
        self.render()

    def edit(self, tid, lbl, parent):
        lbl.pack_forget()
        e = tk.Entry(parent, bg=HEADER, fg=TEXT, insertbackground=TEXT, relief="flat", font=self.f_text)
        task = next(t for t in self.tasks if t["id"] == tid)
        e.insert(0, task["text"])
        e.pack(fill="x", before=parent.winfo_children()[0])
        e.focus_set()

        def commit(_=None):
            new = e.get().strip()
            if new:
                task["text"] = new
                self.save()
            self.render()
        e.bind("<Return>", commit)
        e.bind("<Escape>", lambda _: self.render())

    def capture(self):
        if ImageGrab is None:
            self.hint.config(text="Pillow install karo:  pip install pillow", fg=RED)
            return
        self.root.withdraw()  # apni window chhupao taaki screenshot mein na aaye
        self.root.after(350, self._grab)

    def _grab(self):
        try:
            img = ImageGrab.grab(all_screens=True)
            path = SHOT_DIR / f"shot_{datetime.now():%Y%m%d_%H%M%S}.png"
            img.save(path)
            self.pending_shot = str(path)
            suggestion = ""
            if pytesseract is not None:
                try:
                    txt = pytesseract.image_to_string(img)
                    lines = [l.strip() for l in txt.splitlines() if len(l.strip()) > 3]
                    suggestion = lines[0][:80] if lines else ""
                except Exception:
                    pass
            self.entry.delete(0, "end")
            self.entry.insert(0, suggestion)
            self.hint.config(text="📎 Screenshot ready — task likho aur Enter dabao", fg=GREEN)
        finally:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            if self.collapsed:
                self.toggle_collapse()
            self.entry.focus_force()

    def toggle_collapse(self):
        self.collapsed = not self.collapsed
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if self.collapsed:
            self.body.pack_forget()
            self.root.geometry(f"{self.width}x38+{x}+{y}")
        else:
            self.body.pack(fill="both", expand=True)
            self.root.geometry(f"{self.width}x{self.height}+{x}+{y}")

    # ---------- drag / resize ----------
    def start_drag(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def do_drag(self, e):
        self.root.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def start_resize(self, e):
        self._rx, self._ry, self._rw, self._rh = e.x_root, e.y_root, self.width, self.height

    def do_resize(self, e):
        self.width = max(240, self._rw + e.x_root - self._rx)
        self.height = max(200, self._rh + e.y_root - self._ry)
        self.root.geometry(f"{self.width}x{self.height}")
        self.render()


if __name__ == "__main__":
    FloatingTodo()
