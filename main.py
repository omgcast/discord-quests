import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

DB_FILE = BASE_DIR / "games_db.json"
DETECTABLE_URL = "https://discord.com/api/v9/applications/detectable"

BG_MAIN      = "#313338"
BG_INPUT     = "#1E1F22"
BG_LIST      = "#2B2D31"
BORDER       = "#3F4147"
BLURPLE      = "#5865F2"
BLURPLE_HOV  = "#4752C4"
RED          = "#DA373C"
GREEN        = "#23A55A"
TEXT_MAIN    = "#F2F3F5"
TEXT_MUTED   = "#949BA4"

TEXTS = {
    "en": {
        "title": "Discord Quest Completer",
        "loading": "● Loading database...",
        "downloading": "● Downloading database...",
        "loaded": "● Database loaded: {n} games",
        "db_error": "● DB error: {e}",
        "search_label": "Game title (start typing)",
        "proc_none": "Process: —",
        "proc_info": "Process: {proc}",
        "proc_pid": "Process: {proc}  |  PID {pid}",
        "btn_start": "START",
        "btn_stop": "STOP",
        "active": "● Active: {game}",
        "stopped": "● Stopped",
        "warn_wait": "Wait",
        "warn_wait_msg": "Database is still loading.",
        "warn_notfound": "Not found",
        "warn_notfound_msg": "Game not found.",
        "err_copy": "Copy error",
        "err_launch": "Launch error",
        "stub_text": "Discord Quest Stub Active",
    },
    "ru": {
        "title": "Discord Quest Completer",
        "loading": "● Загрузка базы...",
        "downloading": "● Скачивание базы...",
        "loaded": "● База загружена: {n} игр",
        "db_error": "● Ошибка базы: {e}",
        "search_label": "Название игры (начни печатать)",
        "proc_none": "Процесс: —",
        "proc_info": "Процесс: {proc}",
        "proc_pid": "Процесс: {proc}  |  PID {pid}",
        "btn_start": "ЗАПУСТИТЬ",
        "btn_stop": "ОСТАНОВИТЬ",
        "active": "● Активно: {game}",
        "stopped": "● Остановлено",
        "warn_wait": "Подожди",
        "warn_wait_msg": "База игр ещё не загружена.",
        "warn_notfound": "Не найдено",
        "warn_notfound_msg": "Игра не найдена.",
        "err_copy": "Ошибка копирования",
        "err_launch": "Ошибка запуска",
        "stub_text": "Discord Quest Stub Active",
    },
}


def fetch_and_save_db():
    req = urllib.request.Request(
        DETECTABLE_URL,
        headers={"User-Agent": "Mozilla/5.0 DiscordQuestStub/2.3"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    games = {}
    preferred_os = "win32" if sys.platform == "win32" else "linux"

    for app in data:
        name = app.get("name")
        execs = app.get("executables") or []
        if not name or not execs:
            continue

        matched, fallback = [], []
        for exe in execs:
            if not isinstance(exe, dict) or not exe.get("name"):
                continue
            exe_name = Path(exe["name"]).name
            if exe.get("os") == preferred_os:
                matched.append(exe_name)
            else:
                fallback.append(exe_name)

        procs = sorted(set(matched or fallback))
        if procs:
            games[name] = procs

    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(games, f, ensure_ascii=False)
    return games


def get_base_executable() -> Path:
    if not getattr(sys, "frozen", False):
        if "python" in Path(sys.executable).name.lower():
            if sys.platform == "win32":
                for name in ("pythonw.exe", "python.exe"):
                    candidate = Path(sys.executable).parent / name
                    if candidate.exists():
                        return candidate
            return Path(sys.executable)

    if sys.platform == "win32":
        for name in ("pythonw.exe", "python.exe"):
            found = shutil.which(name)
            if found:
                return Path(found)

        base_exe = getattr(sys, "_base_executable", None)
        if base_exe and Path(base_exe).exists():
            p = Path(base_exe).parent
            for name in ("pythonw.exe", "python.exe"):
                cand = p / name
                if cand.exists():
                    return cand

        try:
            out = subprocess.check_output(
                ["py", "-0p"], text=True, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            for line in out.splitlines():
                folder = Path(line.split()[-1])
                for name in ("pythonw.exe", "python.exe"):
                    cand = folder / name
                    if cand.exists():
                        return cand
        except Exception:
            pass

        win_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        for name in ("System32\\ping.exe", "System32\\notepad.exe"):
            cand = win_dir / name
            if cand.exists():
                return cand
        raise FileNotFoundError("pythonw.exe / python.exe not found")
    else:
        for name in ("python3", "python"):
            found = shutil.which(name)
            if found:
                return Path(found)
        return Path(sys.executable)


def kill_process_by_name(proc_name: str):
    if sys.platform != "win32":
        subprocess.run(["pkill", "-f", proc_name], stderr=subprocess.DEVNULL)
        return
    try:
        subprocess.run(
            ["taskkill", "/f", "/im", proc_name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
    except Exception:
        pass


class DiscordQuestApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.geometry("460x380")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_MAIN)

        self.lang = "en"
        self.games_db = {}
        self.search_index = []
        self.selected_proc = None
        self.selected_game = None
        self.running = False
        self.proc = None
        self.fake_exe = None
        self.work_dir = Path(os.environ.get("TEMP", "/tmp")) / "discord_quest_stub"

        self._build_ui()
        self._apply_language()
        self._load_db_async()

    def t(self, key, **kwargs):
        val = TEXTS[self.lang][key]
        return val.format(**kwargs) if kwargs else val

    def _build_ui(self):
        top = tk.Frame(self.root, bg=BG_MAIN)
        top.pack(fill="x", padx=18, pady=(14, 8))

        self.status_var = tk.StringVar()
        self.status_lbl = tk.Label(
            top, textvariable=self.status_var,
            fg=TEXT_MUTED, bg=BG_MAIN, font=("Segoe UI", 9, "bold")
        )
        self.status_lbl.pack(side="left")

        self.lang_btn = tk.Button(
            top, text="EN", width=4,
            bg=BG_LIST, fg=TEXT_MAIN, activebackground=BORDER,
            activeforeground=TEXT_MAIN, relief="flat", bd=0,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
            command=self._toggle_lang
        )
        self.lang_btn.pack(side="right")

        self.search_lbl = tk.Label(
            self.root, fg=TEXT_MAIN, bg=BG_MAIN, font=("Segoe UI", 9)
        )
        self.search_lbl.pack(anchor="w", padx=18)

        entry_wrap = tk.Frame(self.root, bg=BG_INPUT, highlightbackground=BORDER,
                              highlightcolor=BLURPLE, highlightthickness=1)
        entry_wrap.pack(fill="x", padx=18, pady=(4, 0))

        self.search_var = tk.StringVar()
        self.entry = tk.Entry(
            entry_wrap, textvariable=self.search_var,
            bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=TEXT_MAIN,
            relief="flat", bd=0, font=("Segoe UI", 11)
        )
        self.entry.pack(fill="x", padx=10, pady=9)
        self.entry.bind("<KeyRelease>", self._on_key)
        self.entry.bind("<Down>", self._focus_list)
        self.entry.bind("<Return>", self._on_enter)

        list_wrap = tk.Frame(self.root, bg=BG_LIST, highlightbackground=BORDER,
                             highlightthickness=1)
        list_wrap.pack(fill="both", expand=True, padx=18, pady=(2, 8))

        self.listbox = tk.Listbox(
            list_wrap, bg=BG_LIST, fg=TEXT_MAIN,
            selectbackground=BLURPLE, selectforeground="#FFFFFF",
            relief="flat", bd=0, highlightthickness=0,
            font=("Segoe UI", 10), activestyle="none", height=6
        )
        scroll = tk.Scrollbar(list_wrap, command=self.listbox.yview,
                              bg=BG_LIST, troughcolor=BG_INPUT, bd=0,
                              highlightthickness=0)
        self.listbox.config(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        scroll.pack(side="right", fill="y")

        self.listbox.bind("<<ListboxSelect>>", self._on_list_select)
        self.listbox.bind("<Double-Button-1>", self._on_list_click)
        self.listbox.bind("<Return>", self._on_list_click)

        self.proc_var = tk.StringVar()
        self.proc_lbl = tk.Label(
            self.root, textvariable=self.proc_var,
            fg=TEXT_MUTED, bg=BG_MAIN, font=("Consolas", 9)
        )
        self.proc_lbl.pack(anchor="w", padx=18, pady=(0, 10))

        self.btn = tk.Button(
            self.root, bg=BLURPLE, fg="#FFFFFF",
            activebackground=BLURPLE_HOV, activeforeground="#FFFFFF",
            relief="flat", bd=0, font=("Segoe UI", 11, "bold"),
            cursor="hand2", command=self.toggle_stub
        )
        self.btn.pack(fill="x", padx=18, pady=(0, 16), ipady=10)

    def _toggle_lang(self):
        self.lang = "ru" if self.lang == "en" else "en"
        self._apply_language()

    def _apply_language(self):
        self.root.title(self.t("title"))
        self.lang_btn.config(text=self.lang.upper())
        self.search_lbl.config(text=self.t("search_label"))

        if not self.games_db:
            self._set_status(self.t("loading"), TEXT_MUTED)
        elif not self.running:
            self._set_status(self.t("loaded", n=len(self.games_db)), GREEN)

        self._update_proc_label()

        if self.running:
            self.btn.config(text=self.t("btn_stop"), bg=RED, activebackground="#A1282C")
            if self.selected_game:
                self._set_status(self.t("active", game=self.selected_game), GREEN)
        else:
            self.btn.config(text=self.t("btn_start"), bg=BLURPLE, activebackground=BLURPLE_HOV)

    def _load_db_async(self):
        def worker():
            try:
                if DB_FILE.exists():
                    with open(DB_FILE, "r", encoding="utf-8") as f:
                        games = json.load(f)
                else:
                    self.root.after(0, lambda: self._set_status(self.t("downloading"), TEXT_MUTED))
                    games = fetch_and_save_db()

                self.root.after(0, lambda: self._apply_db(games))
            except Exception as e:
                self.root.after(0, lambda: self._set_status(self.t("db_error", e=e), RED))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_db(self, games: dict):
        self.games_db = games
        names = sorted(games.keys())
        self.search_index = [(n.lower(), n) for n in names]
        self._set_status(self.t("loaded", n=len(names)), GREEN)
        if not self.running:
            self._update_proc_label()

    def _set_status(self, text, color):
        self.status_var.set(text)
        self.status_lbl.config(fg=color)

    def _on_key(self, event=None):
        if event and event.keysym in ("Up", "Down", "Return", "Escape"):
            return
        self._update_suggestions()

    def _update_suggestions(self):
        q = self.search_var.get().strip().lower()
        self.listbox.delete(0, "end")
        self.selected_game = None
        self.selected_proc = None

        if not self.search_index:
            return

        if not q:
            matches = self.search_index[:50]
        else:
            words = q.split()
            prefix = [orig for low, orig in self.search_index if low.startswith(q)]
            contains = [
                orig for low, orig in self.search_index
                if q not in low or not low.startswith(q)
                if all(w in low for w in words)
            ]
            seen = set(prefix)
            matches = list(prefix)
            for orig in contains:
                if orig not in seen:
                    matches.append(orig)
                    seen.add(orig)
                if len(matches) >= 60:
                    break

        for m in matches[:60]:
            self.listbox.insert("end", m)

        if matches:
            self.listbox.selection_set(0)
            self._update_proc_label(matches[0])

    def _update_proc_label(self, game_name=None):
        if game_name is None:
            if self.listbox.size() > 0:
                sel = self.listbox.curselection()
                game_name = self.listbox.get(sel[0]) if sel else self.listbox.get(0)
            elif self.selected_game in self.games_db:
                game_name = self.selected_game

        if game_name and game_name in self.games_db:
            self.selected_game = game_name
            procs = self.games_db[game_name]
            self.selected_proc = procs[0]
            if self.running and self.proc:
                self.proc_var.set(self.t("proc_pid", proc=self.selected_proc, pid=self.proc.pid))
            else:
                self.proc_var.set(self.t("proc_info", proc=self.selected_proc))
        else:
            self.selected_proc = None
            self.proc_var.set(self.t("proc_none"))

    def _on_list_select(self, _event=None):
        sel = self.listbox.curselection()
        if sel:
            self._update_proc_label(self.listbox.get(sel[0]))

    def _focus_list(self, _event=None):
        if self.listbox.size() > 0:
            self.listbox.focus_set()
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(0)
            self.listbox.activate(0)

    def _on_list_click(self, _event=None):
        sel = self.listbox.curselection()
        if sel:
            self._select_game(self.listbox.get(sel[0]))

    def _on_enter(self, _event=None):
        if self.listbox.size() > 0:
            self._select_game(self.listbox.get(0))

    def _select_game(self, game_name):
        self.search_var.set(game_name)
        self._update_proc_label(game_name)
        self.entry.focus_set()
        self.entry.icursor("end")

    def toggle_stub(self):
        if self.running:
            self._stop_stub(self.t("stopped"), TEXT_MUTED)
        else:
            self._start_stub()

    def _resolve_game(self):
        text = self.search_var.get().strip()
        if not text:
            return None

        if text in self.games_db:
            return text
        low = text.lower()
        for g_low, g_orig in self.search_index:
            if g_low == low:
                return g_orig

        if self.listbox.size() > 0:
            return self.listbox.get(0)

        for g_low, g_orig in self.search_index:
            if low in g_low:
                return g_orig
        return None

    def _start_stub(self):
        if not self.search_index:
            messagebox.showwarning(self.t("warn_wait"), self.t("warn_wait_msg"))
            return

        game = self._resolve_game()
        if not game:
            messagebox.showwarning(self.t("warn_notfound"), self.t("warn_notfound_msg"))
            return

        self.search_var.set(game)
        self._update_proc_label(game)
        proc_name = self.selected_proc or self.games_db[game][0]

        kill_process_by_name(Path(proc_name).name)

        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.fake_exe = self.work_dir / Path(proc_name).name

        for _ in range(5):
            try:
                if self.fake_exe.exists():
                    self.fake_exe.unlink()
                break
            except PermissionError:
                time.sleep(0.2)

        try:
            base_exe = get_base_executable()
            shutil.copy2(base_exe, self.fake_exe)
        except Exception as e:
            messagebox.showerror(self.t("err_copy"), str(e))
            return

        stub_text = self.t("stub_text")
        code = (
            "import tkinter as tk; "
            f"r = tk.Tk(); "
            f"r.title({game!r}); "
            "r.geometry('420x200'); "
            f"tk.Label(r, text={stub_text!r}, font=('Segoe UI', 12)).pack(expand=True); "
            "r.mainloop()"
        )

        try:
            if sys.platform == "win32":
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 1
                self.proc = subprocess.Popen(
                    [str(self.fake_exe), "-c", code],
                    startupinfo=si,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
            else:
                self.proc = subprocess.Popen([str(self.fake_exe), "-c", code])
        except Exception as e:
            messagebox.showerror(self.t("err_launch"), str(e))
            return

        self.running = True
        self.proc_var.set(self.t("proc_pid", proc=proc_name, pid=self.proc.pid))
        self.btn.config(text=self.t("btn_stop"), bg=RED, activebackground="#A1282C")
        self._set_status(self.t("active", game=game), GREEN)

    def _stop_stub(self, status_text, color):
        if self.fake_exe:
            kill_process_by_name(self.fake_exe.name)
        elif self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except Exception:
                pass

        if self.fake_exe:
            for _ in range(5):
                try:
                    self.fake_exe.unlink(missing_ok=True)
                    break
                except PermissionError:
                    time.sleep(0.2)

        self.proc = None
        self.running = False
        self._set_status(status_text, color)
        self.btn.config(text=self.t("btn_start"), bg=BLURPLE, activebackground=BLURPLE_HOV)
        self._update_proc_label()


def main():
    root = tk.Tk()
    app = DiscordQuestApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()