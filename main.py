import json
import math
import os
import random
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

DB_FILE = BASE_DIR / "games_db.json"
DB_VERSION = 2
DETECTABLE_URL = "https://discord.com/api/v9/applications/detectable"
STEAM_SEARCH_URL = "https://store.steampowered.com/api/storesearch/?cc=us&l=en&term="

STUB_ROOT_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "DiscordQuestStub"
STUB_TEMP_DIR = STUB_ROOT_DIR / "stub_temp"
MEI_SHARED_DIR = STUB_ROOT_DIR / "mei_shared"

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

REGIONAL_MARKERS = (
    "taiwan", "china", "korea", "garena", "tencent",
    "_tw", "_cn", "_kr", "_kg", " tw/", " cn/", " kr/",
)

INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*]+')

TEXTS = {
    "en": {
        "title": "Discord Quest Completer",
        "loading": "● Loading database...",
        "downloading": "● Updating database from Discord...",
        "loaded": "● Database loaded: {n} games",
        "db_error": "● DB error: {e}",
        "search_label": "Game title (start typing)",
        "exe_label": "Executable path (relative to folder)",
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
        "err_steam": "Steam setup error",
        "stub_text": "Discord Quest Stub Active",
        "steam_mode": "Steam Mode (create steamapps folder & manifest)",
        "steam_searching": "Searching Steam AppID for {game}...",
        "steam_not_found": "Steam AppID not found for this game.\nTurn off Steam Mode to run directly.",
        "steam_found": "Steam AppID found: {appid}",
        "refresh_tip": "Update database from Discord",
        "fun_btn": "FUN",
        "fun_interval": "Interval (s):",
        "fun_start": "START FUN",
        "fun_stop": "STOP FUN",
        "fun_next": "Next in {t:.1f}s",
        "fun_count": "Switched: {n}",
        "fun_active": "● FUN: {game}",
        "fun_bad_interval": "Invalid interval",
        "fun_bad_interval_msg": "Enter a number greater than 0 (e.g. 5).",
    },
    "ru": {
        "title": "Discord Quest Completer",
        "loading": "● Загрузка базы...",
        "downloading": "● Обновление базы из Discord...",
        "loaded": "● База загружена: {n} игр",
        "db_error": "● Ошибка базы: {e}",
        "search_label": "Название игры (начни печатать)",
        "exe_label": "Путь к exe (как ожидает Discord)",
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
        "err_steam": "Ошибка Steam-режима",
        "stub_text": "Discord Quest Stub Active",
        "steam_mode": "Steam Mode (создать папку и manifest в steamapps)",
        "steam_searching": "Поиск Steam AppID для {game}...",
        "steam_not_found": "Steam AppID не найден для этой игры.\nВыключи Steam Mode для обычного запуска.",
        "steam_found": "Steam AppID найден: {appid}",
        "refresh_tip": "Обновить базу из Discord",
        "fun_btn": "FUN",
        "fun_interval": "Интервал (сек):",
        "fun_start": "START FUN",
        "fun_stop": "STOP FUN",
        "fun_next": "Смена через {t:.1f}с",
        "fun_count": "Сменено: {n}",
        "fun_active": "● FUN: {game}",
        "fun_bad_interval": "Неверный интервал",
        "fun_bad_interval_msg": "Укажи число больше 0 (например 5).",
    },
}

FUN_COLORS = [
    "#5865F2",
    "#EB459E",
    "#FEE75C",
    "#57F287",
    "#00B0F4",
    "#9B59B6",
]


def _handle_remove_readonly(func, path, _exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass


def force_delete_dir(target: Path, retries: int = 5):
    if not target or not target.exists():
        return
    for _ in range(retries):
        try:
            shutil.rmtree(target, onerror=_handle_remove_readonly)
        except Exception:
            pass
        if not target.exists():
            return
        if sys.platform == "win32":
            try:
                subprocess.run(
                    ["cmd", "/c", "rmdir", "/s", "/q", str(target)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            except Exception:
                pass
        if not target.exists():
            return
        time.sleep(0.25)


def cleanup_stub_temp(include_mei_shared: bool = False):
    force_delete_dir(STUB_TEMP_DIR)
    if include_mei_shared:
        force_delete_dir(MEI_SHARED_DIR)


def _cleanup_stale_mei_dirs():
    temp_root = Path(os.environ.get("TEMP", "/tmp"))
    if temp_root.exists():
        current_mei = Path(getattr(sys, "_MEIPASS", "")).resolve() if getattr(sys, "_MEIPASS", None) else None
        try:
            for entry in temp_root.iterdir():
                if not entry.is_dir() or not entry.name.startswith("_MEI"):
                    continue
                try:
                    if current_mei and entry.resolve() == current_mei:
                        continue
                    force_delete_dir(entry, retries=2)
                except Exception:
                    pass
        except Exception:
            pass
    if STUB_TEMP_DIR.exists():
        force_delete_dir(STUB_TEMP_DIR, retries=2)


def _build_child_env_without_mei_spam() -> dict:
    env = os.environ.copy()
    MEI_SHARED_DIR.mkdir(parents=True, exist_ok=True)
    STUB_TEMP_DIR.mkdir(parents=True, exist_ok=True)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "0"
    env["TEMP"] = str(STUB_TEMP_DIR)
    env["TMP"] = str(STUB_TEMP_DIR)
    return env


def normalize_exe_path(raw: str) -> str:
    if not raw:
        return ""
    cleaned = raw.strip().lstrip(">").replace("\\", "/")
    parts = [p for p in cleaned.split("/") if p and p not in (".", "..")]
    return "/".join(parts)


def exe_rel_parts(rel_path: str) -> list[str]:
    norm = normalize_exe_path(rel_path)
    if not norm:
        return []
    return norm.split("/")


def sanitize_folder_name(name: str) -> str:
    cleaned = INVALID_WIN_CHARS.sub("_", name).strip(" .")
    return cleaned or "Game"


def _exe_sort_key(entry: tuple[str, bool]):
    path, is_launcher = entry
    low = path.lower()
    is_ascii = all(ord(c) < 128 for c in path)
    is_regional = any(marker in low for marker in REGIONAL_MARKERS)
    return (
        1 if is_launcher else 0,
        0 if is_ascii else 1,
        1 if is_regional else 0,
        len(path),
        low,
    )


def _extract_steam_app_id(app: dict):
    skus = app.get("third_party_skus") or []
    for sku in skus:
        if isinstance(sku, dict) and sku.get("distributor") == "steam" and sku.get("id"):
            return str(sku["id"])
    fallback = app.get("steam_app_id") or app.get("steam_appid")
    return str(fallback) if fallback else None


def fetch_and_save_db() -> dict:
    req = urllib.request.Request(
        DETECTABLE_URL,
        headers={"User-Agent": "Mozilla/5.0 DiscordQuestStub/7.0"}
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

        matched_game, matched_launcher = {}, {}
        fallback_game, fallback_launcher = {}, {}

        for exe in execs:
            if not isinstance(exe, dict) or not exe.get("name"):
                continue
            rel_path = normalize_exe_path(exe["name"])
            if not rel_path:
                continue
            is_launcher = bool(exe.get("is_launcher", False))
            os_name = exe.get("os")

            if os_name == preferred_os:
                target = matched_launcher if is_launcher else matched_game
            else:
                target = fallback_launcher if is_launcher else fallback_game

            target[rel_path.lower()] = (rel_path, is_launcher)

        chosen = matched_game or matched_launcher or fallback_game or fallback_launcher
        if not chosen:
            continue

        procs = [p for p, _ in sorted(chosen.values(), key=_exe_sort_key)]
        games[name] = {
            "procs": procs,
            "steam_app_id": _extract_steam_app_id(app),
        }

    payload = {"version": DB_VERSION, "games": games}
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    return games


def load_local_db():
    if not DB_FILE.exists():
        return None, False
    with open(DB_FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict) and raw.get("version") == DB_VERSION and isinstance(raw.get("games"), dict):
        return raw["games"], True
    if isinstance(raw, dict) and raw:
        return raw, False
    return None, False


def find_steam_appid(game_name: str):
    query = urllib.parse.quote(game_name)
    url = STEAM_SEARCH_URL + query
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    items = data.get("items") or []
    if not items:
        return None

    name_low = game_name.strip().lower()
    for item in items:
        item_name = (item.get("name") or "").strip().lower()
        if item_name == name_low:
            return str(item.get("id"))

    return str(items[0].get("id"))


def kill_process(proc):
    if proc is None:
        return
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        try:
            subprocess.run(
                ["taskkill", "/f", "/pid", str(proc.pid), "/t"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            proc.wait(timeout=3)
            return
        except Exception:
            pass
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def find_steam_dir():
    if sys.platform != "win32":
        return None
    import winreg
    paths = []
    for root, key in [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
    ]:
        try:
            with winreg.OpenKey(root, key) as k:
                name = "InstallPath" if root == winreg.HKEY_LOCAL_MACHINE else "SteamPath"
                val, _ = winreg.QueryValueEx(k, name)
                paths.append(Path(val))
        except OSError:
            pass
    for p in [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Steam",
    ]:
        paths.append(p)
    for p in paths:
        if p.exists() and (p / "steamapps").exists():
            return p
    return None


def setup_fake_steam():
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Steam"
    (base / "steamapps").mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import winreg
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
        winreg.SetValueEx(key, "SteamPath", 0, winreg.REG_SZ, str(base))
        winreg.CloseKey(key)
    return base


def _cleanup_empty_parents(start_dir: Path, stop_at: Path):
    try:
        stop_resolved = stop_at.resolve()
        cur = start_dir.resolve()
        while cur != stop_resolved and stop_resolved in cur.parents:
            if cur.exists() and not any(cur.iterdir()):
                cur.rmdir()
                cur = cur.parent
            else:
                break
    except Exception:
        pass


def create_steam_files(game_name: str, appid: str, rel_exe_path: str, base_exe: Path):
    parts = exe_rel_parts(rel_exe_path)
    if not parts:
        return False, "Invalid executable path", None, None, False, False

    try:
        steam_dir = find_steam_dir()
        if not steam_dir:
            steam_dir = setup_fake_steam()
        steamapps = steam_dir / "steamapps"
        common_dir = steamapps / "common"
        common_dir.mkdir(parents=True, exist_ok=True)

        if len(parts) > 1:
            install_dir_name = parts[0]
            install_dir = common_dir / install_dir_name
            fake_exe = common_dir.joinpath(*parts)
        else:
            install_dir_name = sanitize_folder_name(game_name)
            install_dir = common_dir / install_dir_name
            fake_exe = install_dir / parts[0]

        created_install_dir = not install_dir.exists()
        fake_exe.parent.mkdir(parents=True, exist_ok=True)

        acf_path = steamapps / f"appmanifest_{appid}.acf"
        created_acf = False
        if not acf_path.exists():
            acf_content = f'''"AppState"
{{
\t"appid"\t\t"{appid}"
\t"universe"\t\t"1"
\t"name"\t\t"{game_name}"
\t"StateFlags"\t\t"1026"
\t"installdir"\t\t"{install_dir_name}"
\t"SizeOnDisk"\t\t"100000000"
\t"buildid"\t\t"1"
\t"LastOwner"\t\t"1"
}}
'''
            acf_path.write_text(acf_content, encoding="utf-8")
            created_acf = True

        for _ in range(5):
            try:
                if fake_exe.exists():
                    fake_exe.unlink()
                break
            except PermissionError:
                time.sleep(0.2)

        shutil.copy2(base_exe, fake_exe)
        return True, str(fake_exe), acf_path, install_dir, created_acf, created_install_dir
    except Exception as e:
        return False, str(e), None, None, False, False


class DiscordQuestApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.geometry("480x470")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_MAIN)

        self.lang = "en"
        self.games_db = {}
        self.search_index = []
        self.selected_game = None
        self.selected_proc = None
        self.running = False
        self.proc = None
        self.fake_exe = None
        self.acf_path = None
        self.install_dir = None
        self.created_acf = False
        self.created_install_dir = False
        self.created_in_steam = False
        self.work_dir = Path(os.environ.get("TEMP", "/tmp")) / "discord_quest_stub"

        self.fun_panel_open = False
        self.fun_running = False
        self.fun_interval = 5.0
        self.fun_next_switch = 0.0
        self.fun_switched_count = 0
        self.fun_anim_phase = 0.0
        self.fun_anim_after = None
        self.fun_particles = []
        self.fun_last_game = None

        self._configure_ttk_style()
        self._build_ui()
        self._apply_language()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        threading.Thread(target=_cleanup_stale_mei_dirs, daemon=True).start()
        self._load_db_async()

    def _configure_ttk_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_LIST,
            foreground=TEXT_MAIN,
            arrowcolor=TEXT_MAIN,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            selectbackground=BLURPLE,
            selectforeground="#FFFFFF",
            padding=5,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", BG_INPUT)],
            foreground=[("readonly", TEXT_MAIN)],
            background=[("readonly", BG_LIST)],
        )
        self.root.option_add("*TCombobox*Listbox.background", BG_LIST)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT_MAIN)
        self.root.option_add("*TCombobox*Listbox.selectBackground", BLURPLE)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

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

        self.refresh_btn = tk.Button(
            top, text="↻", width=3,
            bg=BG_LIST, fg=TEXT_MAIN, activebackground=BORDER,
            activeforeground=TEXT_MAIN, relief="flat", bd=0,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
            command=self._refresh_db_async
        )
        self.refresh_btn.pack(side="right", padx=(0, 6))

        self.fun_btn = tk.Button(
            top, text="FUN", width=5,
            bg="#EB459E", fg="#FFFFFF", activebackground="#C2317F",
            activeforeground="#FFFFFF", relief="flat", bd=0,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
            command=self._toggle_fun_panel
        )
        self.fun_btn.pack(side="right", padx=(0, 6))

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
        self.entry.pack(fill="x", padx=10, pady=8)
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
            font=("Segoe UI", 10), activestyle="none", height=5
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

        self.exe_lbl = tk.Label(
            self.root, fg=TEXT_MAIN, bg=BG_MAIN, font=("Segoe UI", 9)
        )
        self.exe_lbl.pack(anchor="w", padx=18, pady=(0, 3))

        self.exe_var = tk.StringVar()
        self.exe_combo = ttk.Combobox(
            self.root, textvariable=self.exe_var,
            state="readonly", style="Dark.TCombobox",
            font=("Consolas", 9)
        )
        self.exe_combo.pack(fill="x", padx=18, pady=(0, 6))
        self.exe_combo.bind("<<ComboboxSelected>>", self._on_exe_select)

        self.proc_var = tk.StringVar()
        self.proc_lbl = tk.Label(
            self.root, textvariable=self.proc_var,
            fg=TEXT_MUTED, bg=BG_MAIN, font=("Consolas", 8),
            anchor="w"
        )
        self.proc_lbl.pack(fill="x", padx=18, pady=(0, 6))

        self.steam_var = tk.BooleanVar(value=True)
        self.steam_chk = tk.Checkbutton(
            self.root, variable=self.steam_var,
            bg=BG_MAIN, fg=TEXT_MAIN, selectcolor=BG_INPUT,
            activebackground=BG_MAIN, activeforeground=TEXT_MAIN,
            font=("Segoe UI", 9), highlightthickness=0, bd=0,
            anchor="w"
        )
        self.steam_chk.pack(fill="x", padx=15, pady=(0, 10))

        self.fun_panel = tk.Frame(
            self.root, bg=BG_LIST, highlightbackground="#EB459E",
            highlightthickness=1
        )
        fun_top = tk.Frame(self.fun_panel, bg=BG_LIST)
        fun_top.pack(fill="x", padx=10, pady=(8, 6))

        self.fun_interval_lbl = tk.Label(
            fun_top, fg=TEXT_MAIN, bg=BG_LIST, font=("Segoe UI", 9)
        )
        self.fun_interval_lbl.pack(side="left")

        self.fun_interval_var = tk.StringVar(value="5")
        self.fun_interval_entry = tk.Entry(
            fun_top, textvariable=self.fun_interval_var, width=5,
            bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=TEXT_MAIN,
            relief="flat", bd=0, font=("Consolas", 10, "bold"),
            justify="center", highlightbackground=BORDER, highlightthickness=1,
            highlightcolor="#EB459E"
        )
        self.fun_interval_entry.pack(side="left", padx=(6, 10), ipady=3)

        self.fun_count_var = tk.StringVar()
        self.fun_count_lbl = tk.Label(
            fun_top, textvariable=self.fun_count_var,
            fg=TEXT_MUTED, bg=BG_LIST, font=("Segoe UI", 8)
        )
        self.fun_count_lbl.pack(side="left")

        self.fun_toggle_btn = tk.Button(
            fun_top, bg="#EB459E", fg="#FFFFFF",
            activebackground="#C2317F", activeforeground="#FFFFFF",
            relief="flat", bd=0, font=("Segoe UI", 9, "bold"),
            cursor="hand2", padx=10, pady=3, command=self.toggle_fun
        )
        self.fun_toggle_btn.pack(side="right")

        self.fun_canvas = tk.Canvas(
            self.fun_panel, height=46, bg=BG_INPUT,
            highlightthickness=0, bd=0
        )
        self.fun_canvas.pack(fill="x", padx=10, pady=(0, 8))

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
        self.exe_lbl.config(text=self.t("exe_label"))
        self.steam_chk.config(text=self.t("steam_mode"))
        self.fun_btn.config(text=self.t("fun_btn"))
        self.fun_interval_lbl.config(text=self.t("fun_interval"))
        self.fun_count_var.set(self.t("fun_count", n=self.fun_switched_count))
        if self.fun_running:
            self.fun_toggle_btn.config(text=self.t("fun_stop"), bg=RED, activebackground="#A1282C")
        else:
            self.fun_toggle_btn.config(text=self.t("fun_start"), bg="#EB459E", activebackground="#C2317F")

        if not self.games_db:
            self._set_status(self.t("loading"), TEXT_MUTED)
        elif not self.running:
            self._set_status(self.t("loaded", n=len(self.games_db)), GREEN)

        self._update_proc_label()

        if self.running:
            self.btn.config(text=self.t("btn_stop"), bg=RED, activebackground="#A1282C")
            if self.selected_game:
                key = "fun_active" if self.fun_running else "active"
                self._set_status(self.t(key, game=self.selected_game), "#EB459E" if self.fun_running else GREEN)
        else:
            self.btn.config(text=self.t("btn_start"), bg=BLURPLE, activebackground=BLURPLE_HOV)

    def _load_db_async(self):
        def worker():
            try:
                games, is_current = load_local_db()
                if games and is_current:
                    self.root.after(0, lambda: self._apply_db(games))
                    return
                if games:
                    self.root.after(0, lambda: self._apply_db(games))
                self.root.after(0, lambda: self._set_status(self.t("downloading"), TEXT_MUTED))
                fresh = fetch_and_save_db()
                self.root.after(0, lambda: self._apply_db(fresh))
            except Exception as e:
                if not self.games_db:
                    self.root.after(0, lambda: self._set_status(self.t("db_error", e=e), RED))

        threading.Thread(target=worker, daemon=True).start()

    def _refresh_db_async(self):
        def worker():
            self.root.after(0, lambda: self.refresh_btn.config(state="disabled"))
            self.root.after(0, lambda: self._set_status(self.t("downloading"), TEXT_MUTED))
            try:
                fresh = fetch_and_save_db()
                self.root.after(0, lambda: self._apply_db(fresh))
            except Exception as e:
                self.root.after(0, lambda: self._set_status(self.t("db_error", e=e), RED))
            finally:
                self.root.after(0, lambda: self.refresh_btn.config(state="normal"))

        threading.Thread(target=worker, daemon=True).start()

    def _apply_db(self, games: dict):
        self.games_db = games
        names = sorted(games.keys())
        self.search_index = [(n.lower(), n) for n in names]
        if not self.running:
            self._set_status(self.t("loaded", n=len(names)), GREEN)
        if self.search_var.get().strip():
            self._update_suggestions(keep_query=True)
        elif not self.running:
            self._update_proc_label()

    def _set_status(self, text, color):
        self.status_var.set(text)
        self.status_lbl.config(fg=color)

    def _on_key(self, event=None):
        if event and event.keysym in ("Up", "Down", "Return", "Escape"):
            return
        self._update_suggestions()

    def _update_suggestions(self, keep_query=False):
        q = self.search_var.get().strip().lower()
        self.listbox.delete(0, "end")
        if not keep_query:
            self.selected_game = None
            self.selected_proc = None

        if not self.search_index:
            return

        if not q:
            matches = [orig for _, orig in self.search_index[:50]]
        else:
            words = q.split()
            prefix = [orig for low, orig in self.search_index if low.startswith(q)]
            contains = [
                orig for low, orig in self.search_index
                if not low.startswith(q) and all(w in low for w in words)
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
        else:
            self._update_proc_label(None)

    def _on_exe_select(self, _event=None):
        chosen = self.exe_var.get().strip()
        if chosen:
            self.selected_proc = chosen
            if self.running and self.proc:
                self.proc_var.set(self.t("proc_pid", proc=chosen, pid=self.proc.pid))
            else:
                self.proc_var.set(self.t("proc_info", proc=chosen))

    def _update_proc_label(self, game_name=None):
        if game_name is None:
            if self.listbox.size() > 0:
                sel = self.listbox.curselection()
                game_name = self.listbox.get(sel[0]) if sel else self.listbox.get(0)
            elif self.selected_game in self.games_db:
                game_name = self.selected_game

        if game_name and game_name in self.games_db:
            changed_game = game_name != self.selected_game
            self.selected_game = game_name
            procs = self.games_db[game_name].get("procs") or []
            self.exe_combo["values"] = procs
            if procs:
                if changed_game or self.selected_proc not in procs:
                    self.selected_proc = procs[0]
                self.exe_var.set(self.selected_proc)
                if self.running and self.proc:
                    self.proc_var.set(self.t("proc_pid", proc=self.selected_proc, pid=self.proc.pid))
                else:
                    self.proc_var.set(self.t("proc_info", proc=self.selected_proc))
            else:
                self.selected_proc = None
                self.exe_var.set("")
                self.proc_var.set(self.t("proc_none"))
        else:
            self.selected_proc = None
            self.exe_combo["values"] = []
            self.exe_var.set("")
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
        if self.fun_running:
            self._stop_fun()
        elif self.running:
            self._stop_stub(self.t("stopped"), TEXT_MUTED)
        else:
            self._start_stub()

    def _toggle_fun_panel(self):
        if self.fun_panel_open:
            if self.fun_running:
                return
            self.fun_panel.pack_forget()
            self.root.geometry("480x470")
            self.fun_panel_open = False
        else:
            self.fun_panel.pack(fill="x", padx=18, pady=(0, 10), before=self.btn)
            self.root.geometry("480x575")
            self.fun_panel_open = True
            self._draw_fun_idle()

    def _draw_fun_idle(self):
        c = self.fun_canvas
        c.update_idletasks()
        w = max(c.winfo_width(), 420)
        h = 46
        c.delete("all")
        c.create_text(
            w / 2, h / 2,
            text="READY FOR CHAOS  ✦",
            fill=TEXT_MUTED, font=("Consolas", 9, "bold")
        )

    def _parse_fun_interval(self):
        raw = self.fun_interval_var.get().strip().replace(",", ".")
        try:
            val = float(raw)
        except ValueError:
            return None
        if val <= 0:
            return None
        return max(0.5, val)

    def toggle_fun(self):
        if self.fun_running:
            self._stop_fun()
        else:
            self._start_fun()

    def _start_fun(self):
        if not self.games_db:
            messagebox.showwarning(self.t("warn_wait"), self.t("warn_wait_msg"))
            return
        interval = self._parse_fun_interval()
        if interval is None:
            messagebox.showwarning(self.t("fun_bad_interval"), self.t("fun_bad_interval_msg"))
            return

        if not self.fun_panel_open:
            self._toggle_fun_panel()

        self.fun_interval = interval
        self.fun_running = True
        self.fun_switched_count = 0
        self.fun_anim_phase = 0.0
        self.fun_interval_entry.config(state="disabled")
        self.fun_toggle_btn.config(text=self.t("fun_stop"), bg=RED, activebackground="#A1282C")
        self.fun_count_var.set(self.t("fun_count", n=0))

        w = max(self.fun_canvas.winfo_width(), 420)
        self.fun_particles = [
            {
                "x": random.uniform(0, w),
                "y": random.uniform(4, 34),
                "vx": random.uniform(-2.2, 2.2) or 1.2,
                "vy": random.uniform(-0.8, 0.8),
                "r": random.uniform(1.5, 3.2),
                "color": random.choice(FUN_COLORS),
            }
            for _ in range(18)
        ]

        self._fun_switch_random_game()
        self._fun_tick()

    def _stop_fun(self):
        self.fun_running = False
        if self.fun_anim_after is not None:
            try:
                self.root.after_cancel(self.fun_anim_after)
            except Exception:
                pass
            self.fun_anim_after = None

        self.fun_interval_entry.config(state="normal")
        self.fun_toggle_btn.config(text=self.t("fun_start"), bg="#EB459E", activebackground="#C2317F")
        self.fun_panel.config(highlightbackground="#EB459E")
        self._stop_stub(self.t("stopped"), TEXT_MUTED)
        if self.fun_panel_open:
            self._draw_fun_idle()

    def _pick_random_game(self):
        names = list(self.games_db.keys())
        if not names:
            return None
        if len(names) > 1 and self.fun_last_game in names:
            for _ in range(5):
                pick = random.choice(names)
                if pick != self.fun_last_game:
                    return pick
        return random.choice(names)

    def _fun_switch_random_game(self):
        if self.running:
            kill_process(self.proc)
            self._cleanup_files(wipe_temp=False)
            self.proc = None
            self.fake_exe = None
            self.running = False

        game = self._pick_random_game()
        if not game:
            return

        self.fun_last_game = game
        self.search_var.set(game)
        self._update_suggestions(keep_query=True)
        self._update_proc_label(game)

        ok = self._start_stub(game_override=game, silent=True)
        if ok:
            self.fun_switched_count += 1
            self.fun_count_var.set(self.t("fun_count", n=self.fun_switched_count))
            self._set_status(self.t("fun_active", game=game), "#EB459E")
        self.fun_next_switch = time.monotonic() + self.fun_interval

    def _fun_tick(self):
        if not self.fun_running:
            return

        now = time.monotonic()
        remaining = self.fun_next_switch - now
        if remaining <= 0:
            self._fun_switch_random_game()
            remaining = self.fun_interval

        self._draw_fun_animation(max(0.0, remaining))
        self.fun_anim_after = self.root.after(50, self._fun_tick)

    def _draw_fun_animation(self, remaining: float):
        c = self.fun_canvas
        w = max(c.winfo_width(), 420)
        h = 46
        c.delete("all")

        self.fun_anim_phase += 0.25
        phase = self.fun_anim_phase

        border_color = FUN_COLORS[int(phase * 0.8) % len(FUN_COLORS)]
        self.fun_panel.config(highlightbackground=border_color)
        if self.running and self.fun_running:
            self.status_lbl.config(fg=border_color)

        bar_count = 20
        bar_w = w / bar_count
        for i in range(bar_count):
            wave = (math.sin(phase + i * 0.55) + 1.0) * 0.5
            wave2 = (math.cos(phase * 1.4 - i * 0.35) + 1.0) * 0.5
            bar_h = 6 + (wave * 0.65 + wave2 * 0.35) * (h - 14)
            color = FUN_COLORS[(i + int(phase * 0.6)) % len(FUN_COLORS)]
            x0 = i * bar_w + 2
            x1 = (i + 1) * bar_w - 2
            c.create_rectangle(x0, h - 6 - bar_h, x1, h - 6, fill=color, outline="")

        for p in self.fun_particles:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            if p["x"] < 0 or p["x"] > w:
                p["vx"] *= -1
            if p["y"] < 2 or p["y"] > h - 10:
                p["vy"] *= -1
            r = p["r"]
            c.create_oval(
                p["x"] - r, p["y"] - r, p["x"] + r, p["y"] + r,
                fill="#FFFFFF", outline=""
            )

        ratio = max(0.0, min(1.0, remaining / max(self.fun_interval, 0.1)))
        c.create_rectangle(0, h - 5, w, h, fill=BG_MAIN, outline="")
        c.create_rectangle(0, h - 5, w * ratio, h, fill=border_color, outline="")

        label = self.t("fun_next", t=remaining)
        pw, ph = 148, 22
        cx, cy = w / 2, (h - 5) / 2
        c.create_rectangle(cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2, fill=BG_INPUT, outline=border_color, width=1)
        c.create_text(cx, cy, text=label, fill=TEXT_MAIN, font=("Consolas", 9, "bold"))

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

    def _start_stub(self, game_override=None, silent=False):
        if not self.search_index:
            if not silent:
                messagebox.showwarning(self.t("warn_wait"), self.t("warn_wait_msg"))
            return False

        game = game_override or self._resolve_game()
        if not game:
            if not silent:
                messagebox.showwarning(self.t("warn_notfound"), self.t("warn_notfound_msg"))
            return False

        self.search_var.set(game)
        self._update_proc_label(game)
        game_data = self.games_db[game]
        rel_proc = self.selected_proc or (game_data.get("procs") or [None])[0]
        if not rel_proc:
            if not silent:
                messagebox.showwarning(self.t("warn_notfound"), self.t("warn_notfound_msg"))
            return False

        parts = exe_rel_parts(rel_proc)
        if not parts:
            if not silent:
                messagebox.showerror(self.t("err_launch"), f"Invalid executable path: {rel_proc}")
            return False

        appid = game_data.get("steam_app_id")
        base_exe = Path(sys.executable)
        self.created_acf = False
        self.created_install_dir = False
        self.created_in_steam = False
        self.acf_path = None
        self.install_dir = None

        use_steam = self.steam_var.get()
        if use_steam and not appid:
            if silent:
                use_steam = False
            else:
                self._set_status(self.t("steam_searching", game=game), TEXT_MUTED)
                self.root.update_idletasks()
                appid = find_steam_appid(game)
                if not appid:
                    self._set_status(self.t("loaded", n=len(self.games_db)), GREEN)
                    messagebox.showwarning(self.t("title"), self.t("steam_not_found"))
                    return False
                self.games_db[game]["steam_app_id"] = str(appid)
                self._set_status(self.t("steam_found", appid=appid), GREEN)
                self.root.update_idletasks()

        if use_steam:
            ok, result, acf_path, install_dir, created_acf, created_dir = create_steam_files(
                game, str(appid), rel_proc, base_exe
            )
            if not ok:
                if not silent:
                    messagebox.showerror(self.t("err_steam"), result)
                return False
            self.fake_exe = Path(result)
            self.acf_path = acf_path
            self.install_dir = install_dir
            self.created_acf = created_acf
            self.created_install_dir = created_dir
            self.created_in_steam = True
        else:
            self.fake_exe = self.work_dir.joinpath(*parts)
            try:
                self.fake_exe.parent.mkdir(parents=True, exist_ok=True)
                for _ in range(5):
                    try:
                        if self.fake_exe.exists():
                            self.fake_exe.unlink()
                        break
                    except PermissionError:
                        time.sleep(0.2)
                shutil.copy2(base_exe, self.fake_exe)
            except Exception as e:
                if not silent:
                    messagebox.showerror(self.t("err_copy"), str(e))
                return False

        try:
            if getattr(sys, "frozen", False):
                args = [str(self.fake_exe), "--stub-title", game, "--stub-proc", rel_proc]
            else:
                args = [str(self.fake_exe), str(Path(__file__).resolve()), "--stub-title", game, "--stub-proc", rel_proc]
            child_env = _build_child_env_without_mei_spam() if getattr(sys, "frozen", False) else None
            if sys.platform == "win32":
                self.proc = subprocess.Popen(args, env=child_env, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                self.proc = subprocess.Popen(args, env=child_env)
        except Exception as e:
            self._cleanup_files(wipe_temp=True)
            if not silent:
                messagebox.showerror(self.t("err_launch"), str(e))
            return False

        self.running = True
        self.proc_var.set(self.t("proc_pid", proc=rel_proc, pid=self.proc.pid))
        self.btn.config(text=self.t("btn_stop"), bg=RED, activebackground="#A1282C")
        if not self.fun_running:
            self._set_status(self.t("active", game=game), GREEN)
            self.root.after(1000, self._check_proc)
        return True

    def _check_proc(self):
        if not self.running or self.fun_running:
            return
        if self.proc and self.proc.poll() is not None:
            self._stop_stub(self.t("stopped"), TEXT_MUTED)
            return
        self.root.after(1000, self._check_proc)

    def _cleanup_files(self, wipe_temp: bool = True):
        if self.fake_exe:
            for _ in range(5):
                try:
                    self.fake_exe.unlink(missing_ok=True)
                    break
                except PermissionError:
                    time.sleep(0.2)
            if not self.created_in_steam:
                _cleanup_empty_parents(self.fake_exe.parent, self.work_dir)
            elif self.install_dir and not self.created_install_dir:
                _cleanup_empty_parents(self.fake_exe.parent, self.install_dir)

        if self.created_acf and self.acf_path:
            try:
                self.acf_path.unlink(missing_ok=True)
            except Exception:
                pass

        if self.created_install_dir and self.install_dir:
            force_delete_dir(self.install_dir)

        if wipe_temp:
            cleanup_stub_temp(include_mei_shared=False)

    def _stop_stub(self, status_text, color):
        kill_process(self.proc)
        self._cleanup_files(wipe_temp=True)

        self.proc = None
        self.fake_exe = None
        self.running = False
        self.acf_path = None
        self.install_dir = None
        self.created_acf = False
        self.created_install_dir = False
        self.created_in_steam = False
        self._set_status(status_text, color)
        self.btn.config(text=self.t("btn_start"), bg=BLURPLE, activebackground=BLURPLE_HOV)
        self._update_proc_label()

    def _on_close(self):
        self.fun_running = False
        if self.fun_anim_after is not None:
            try:
                self.root.after_cancel(self.fun_anim_after)
            except Exception:
                pass
        if self.running:
            kill_process(self.proc)
            self._cleanup_files(wipe_temp=False)
        cleanup_stub_temp(include_mei_shared=True)
        self.root.destroy()


def main():
    if "--stub-title" in sys.argv:
        idx = sys.argv.index("--stub-title")
        title = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "Game"
        proc_text = ""
        if "--stub-proc" in sys.argv:
            pidx = sys.argv.index("--stub-proc")
            proc_text = sys.argv[pidx + 1] if len(sys.argv) > pidx + 1 else ""

        root = tk.Tk()
        root.title(title)
        root.geometry("420x200")
        root.configure(bg=BG_MAIN)
        frame = tk.Frame(root, bg=BG_MAIN)
        frame.pack(expand=True, padx=16)
        tk.Label(
            frame, text="Discord Quest Stub Active",
            fg=TEXT_MAIN, bg=BG_MAIN, font=("Segoe UI", 12, "bold")
        ).pack(pady=(0, 8))
        if proc_text:
            tk.Label(
                frame, text=proc_text,
                fg=TEXT_MUTED, bg=BG_MAIN, font=("Consolas", 9)
            ).pack()
        root.mainloop()
        return

    root = tk.Tk()
    app = DiscordQuestApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
