import os
import sys
sys.dont_write_bytecode = True
import ctypes
import subprocess
import time
import threading
import re
import psutil
import random
import json
import base64
import winreg
import traceback

physical_h = ctypes.windll.user32.GetSystemMetrics(1)
if physical_h == 0:
    physical_h = 1080
hdc = ctypes.windll.user32.GetDC(0)
dpi_x = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
ctypes.windll.user32.ReleaseDC(0, hdc)
system_scale = dpi_x / 96.0
max_safe_scale = (physical_h - 80) / 600.0
final_scale = min(1.0, max_safe_scale)
if final_scale < 0.6:
    final_scale = 0.6

os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
os.environ["QT_SCALE_FACTOR"] = str(final_scale)

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QEvent, QSize, QPoint
from PyQt6.QtGui import QColor, QIcon, QPixmap, QImage, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QColorDialog, QFileDialog, QInputDialog, QSlider, QScrollArea, QDialog, QMessageBox, QStackedWidget, QLabel, QTextEdit
)

if False:
    import bin.wgo.widgets
    import bin.wgo.updater
    import bin.wgo.diagnostics
    import bin.wgo.method_engine
    import bin.proxy.config
    import bin.proxy.tg_proxy
    import bin.proxy.cf_websocket
    import bin.proxy.bridge
    import bin.proxy.pool
    import bin.proxy.raw_websocket
    import bin.proxy.event_loop
    import bin.proxy.fake_tls
    import bin.proxy.cf_h2
    import bin.proxy.h2_transport
    import bin.proxy.balancer
    import bin.proxy.network_debug
    import bin.proxy.utils
    import bin.proxy._aes
    import requests
    import urllib3
    import certifi
    import zipfile
    import secrets
    import pystray
    import pystray._win32
    import PIL.Image
    import PIL.IcoImagePlugin
    import PIL.PngImagePlugin
    import PIL.JpegImagePlugin
    import PIL.WebPImagePlugin
    import PIL.BmpImagePlugin
    import webbrowser
    import shutil
    import asyncio
    import concurrent.futures
    import pythonping
    import cryptography
    import cryptography.hazmat.primitives.ciphers
    import cryptography.hazmat.primitives.ciphers.algorithms
    import cryptography.hazmat.primitives.ciphers.modes
    import cryptography.hazmat.primitives.asymmetric.x25519
    import cffi
    import h2
    import h2.connection
    import h2.config
    import h2.events
    import h2.errors
    import h2.exceptions
    import h2.settings
    import hpack
    import hyperframe
    import h11
    import anyio
    import httpx
    import httpcore

_proxy_cache = None

def _get_proxy_modules():
    global _proxy_cache
    if _proxy_cache is None:
        from bin.proxy.config import proxy_config
        from bin.proxy.tg_proxy import _run
        _proxy_cache = (proxy_config, _run)
    return _proxy_cache

def _open_url(url):
    import webbrowser
    webbrowser.open(url)

_sys_stdout, _sys_stderr = sys.stdout, sys.stderr

class StreamToLog:
    def __init__(self, stream, err=False):
        self.stream, self.err, self.app = stream, err, None

    def write(self, msg):
        if self.stream:
            self.stream.write(msg)
        if self.app and getattr(self.app, "dev_mode_var", None) and self.app.dev_mode_var.get():
            for line in msg.splitlines():
                if line.strip():
                    self.app.after(0, lambda l=line.strip(): self.app.log(l, "error" if self.err else None))

    def flush(self):
        if self.stream:
            self.stream.flush()

sys.stdout = StreamToLog(_sys_stdout)
sys.stderr = StreamToLog(_sys_stderr, err=True)

print(f"[DPI Check] Raw DPI: {dpi_x}")
print(f"[DPI Check] Monitor Height: {physical_h}px")
print(f"[DPI Check] OS Scale: {system_scale * 100:.0f}%")
print(f"[DPI Check] Final Scale: {final_scale * 100:.0f}%\n")

CURRENT_VERSION = "1.7.0"
UPDATE_URL = "https://gist.githubusercontent.com/Windows22022/f6255eea199ed04891a48e607e61a71a/raw/WGo"
DISCORD_LINK = "https://discord.gg/SEv2hWNWet"
DOWNLOAD_URL = "https://github.com/Windows22022/WGo/releases/latest"
CLOUD_BASE_URLS = [
    "https://raw.githubusercontent.com/Windows22022/WGo/main/lists/",
    "https://cdn.jsdelivr.net/gh/Windows22022/WGo@main/lists/"
]

base_path = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
bin_path = os.path.join(base_path, "bin")
lists_path = os.path.join(base_path, "lists")
proxy_path = os.path.join(bin_path, "proxy")
wgo_path = os.path.join(bin_path, "wgo")
logo_path = os.path.join(wgo_path, "logo")
icon_path = os.path.join(bin_path, "icon.ico")
app_data_path = os.getenv('LOCALAPPDATA')
wgo_dir = os.path.join(app_data_path, "WGo")
custom_hosts_path = os.path.join(lists_path, "hosts.txt")
methods_file = os.path.join(lists_path, "methods.txt")
custom_methods_file = os.path.join(lists_path, "methods-custom.txt")
config_file = os.path.join(wgo_dir, "config.json")
stats_file = os.path.join(wgo_dir, "stats.json")
log_file = os.path.join(wgo_dir, "wgo.log")

if not os.path.exists(wgo_dir):
    os.makedirs(wgo_dir)
if not os.path.exists(bin_path):
    os.makedirs(bin_path)
if not os.path.exists(wgo_path):
    os.makedirs(wgo_path)
if not os.path.exists(logo_path):
    os.makedirs(logo_path)
if getattr(sys, 'frozen', False):
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        for p in (meipass, os.path.join(meipass, "bin"), os.path.join(meipass, "bin", "proxy"), os.path.join(meipass, "bin", "wgo")):
            if p not in sys.path:
                sys.path.insert(0, p)
if bin_path not in sys.path:
    sys.path.append(bin_path)
if proxy_path not in sys.path:
    sys.path.append(proxy_path)
if wgo_path not in sys.path:
    sys.path.append(wgo_path)

def _resolve_asset(filename):
    candidates = [os.path.join(wgo_path, filename), os.path.join(bin_path, filename)]
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        candidates.extend([os.path.join(meipass, "bin", "wgo", filename), os.path.join(meipass, "bin", filename)])
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]

discord_icon_path = _resolve_asset("discord.png")
heart_icon_path = _resolve_asset("heart.png")
gear_icon_path = _resolve_asset("gear.png")
nav_home_icon_path = _resolve_asset("nav_home.png")
nav_method_icon_path = _resolve_asset("nav_method.png")
nav_sites_icon_path = _resolve_asset("nav_sites.png")
nav_diag_icon_path = _resolve_asset("nav_diag.png")
nav_logs_icon_path = _resolve_asset("nav_logs.png")

def load_stats():
    default_stats = {
        "app_launches": 0,
        "tg_starts": 0,
        "dpi_starts": 0,
        "total_work_time": 0,
        "first_run_date": time.strftime("%d.%m.%Y")
    }
    old_stats_file = os.path.join(base_path, "stats.json")
    target_file = stats_file
    if not os.path.exists(stats_file) and os.path.exists(old_stats_file):
        target_file = old_stats_file

    if os.path.exists(target_file):
        try:
            with open(target_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                default_stats.update(data)
        except Exception:
            pass
    return default_stats

def save_stats(stats):
    try:
        with open(stats_file, "w", encoding="utf-8") as f:
            json.dump(stats, f, ensure_ascii=False, indent=4)
    except Exception:
        pass

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

if not is_admin():
    args = sys.argv[1:] if getattr(sys, 'frozen', False) else sys.argv
    params = " ".join(f'"{a}"' for a in args)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    shell32.ShellExecuteW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
    shell32.ShellExecuteW.restype = ctypes.c_void_p
    res = shell32.ShellExecuteW(None, "runas", sys.executable, params, base_path, 1)
    if not res or int(res) <= 32:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.CreateWindowExW.restype = ctypes.c_void_p
        user32.CreateWindowExW.argtypes = [ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        user32.LoadImageW.restype = ctypes.c_void_p
        user32.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        user32.MessageBoxW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
        user32.MessageBoxW.restype = ctypes.c_int

        owner_hwnd = user32.CreateWindowExW(0, "Static", "WGo", 0, 0, 0, 0, 0, None, None, None, None)
        if owner_hwnd and os.path.exists(icon_path):
            hicon_sm = user32.LoadImageW(None, icon_path, 1, 16, 16, 0x00000010)
            hicon_lg = user32.LoadImageW(None, icon_path, 1, 32, 32, 0x00000010)
            if hicon_sm:
                user32.SendMessageW(owner_hwnd, 0x0080, 0, hicon_sm)
            if hicon_lg:
                user32.SendMessageW(owner_hwnd, 0x0080, 1, hicon_lg)

        user32.MessageBoxW(
            owner_hwnd,
            "В доступе отказано. Запуск приложения невозможен без прав администратора.\n\nОтсутствие повышенных привилегий блокирует доступ WGo к конфигурации сетевого драйвера и маршрутизации прокси-служб.",
            "WGo",
            0x00000010 | 0x00010000
        )
    os._exit(0)

def check_single_instance():
    try:
        if os.path.exists(config_file):
            with open(config_file, "r", encoding="utf-8") as f:
                if json.load(f).get("dev_mode", False):
                    return None, None
    except Exception:
        pass
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    k32.CreateEventW.restype = ctypes.c_void_p
    k32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_bool, ctypes.c_wchar_p]
    k32.SetEvent.argtypes = [ctypes.c_void_p]

    mutex = k32.CreateMutexW(None, False, "WGo")
    last_err = ctypes.get_last_error()
    show_event = k32.CreateEventW(None, False, False, "WGo_Show_Event")

    if last_err == 183:
        if show_event:
            k32.SetEvent(show_event)
        os._exit(0)
    return mutex, show_event

_app_mutex, _show_event = check_single_instance()

from bin.wgo.widgets import (
    detect_system_dark, apply_dwm_titlebar_theme, make_font, contrast_text_color, ObservableVar,
    RoundedFrame, ThemedLabel, HoverIconLabel, StyledButton,
    OptionMenuWidget, ToggleSwitch, StyledCheckBox, StyledEntry,
    SmoothScrollArea, SmoothLogTextEdit, LogContainerFrame,
    TreeConnectorRow, CreditsCard, BadgeAvatar, ListTileButton,
    SidebarNavButton, ServiceTileWidget, SmoothServicesGrid, ActionPopupMenu, DropZoneWidget, SegmentedControl, DomainListRow, AppPickerRow, TrackedDomainRow, ThinProgressBar, CustomMethodRow, SlidingStackedWidget, WGoLogoWidget,
    WallpaperRootFrame, ThemePresetCard, ColorSwatchCard, LivePulseDot, SnowOverlayWidget
)
from bin.wgo.updater import UpdaterMixin, parse_version

_THEME_COLOR_KEYS = ("bg", "sidebar", "card", "border", "text")

FIRST_RUN_ACCENTS = [
    "#0ea5e9",
    "#3b82f6",
    "#6366f1",
    "#8b5cf6",
    "#ec4899",
    "#f43f5e",
    "#f97316",
    "#eab308",
    "#22c55e",
    "#14b8a6",
]

THEME_PRESETS = [
    {
        "id": "system", "name": "Авто", "mode": "System",
        "colors": {"bg": "#080808", "sidebar": "#0c0c0e", "card": "#0c0c0e", "border": "#1c1c21", "text": "#ffffff", "accent": "#0ea5e9"},
    },
    {
        "id": "oled", "name": "OLED", "mode": "Dark",
        "colors": {"bg": "#080808", "sidebar": "#0c0c0e", "card": "#0c0c0e", "border": "#1c1c21", "text": "#ffffff", "accent": "#0ea5e9"},
    },
    {
        "id": "light", "name": "Светлая", "mode": "Light",
        "colors": {"bg": "#f2f2f2", "sidebar": "#e9e9ed", "card": "#e9e9ed", "border": "#d4d4dc", "text": "#141418", "accent": "#0ea5e9"},
    },
    {
        "id": "graphite", "name": "Графит", "mode": "Dark",
        "colors": {"bg": "#111217", "sidebar": "#161820", "card": "#1a1c24", "border": "#2a2d3a", "text": "#f0f2f8", "accent": "#6366f1"},
    },
    {
        "id": "midnight", "name": "Полночь", "mode": "Dark",
        "colors": {"bg": "#070d1a", "sidebar": "#0b1326", "card": "#0f1a31", "border": "#1d2f52", "text": "#ebf2ff", "accent": "#38bdf8"},
    },
    {
        "id": "amethyst", "name": "Аметист", "mode": "Dark",
        "colors": {"bg": "#0d0815", "sidebar": "#140d21", "card": "#1a112b", "border": "#2e204a", "text": "#f3ecff", "accent": "#a855f7"},
    },
    {
        "id": "forest", "name": "Изумруд", "mode": "Dark",
        "colors": {"bg": "#07110c", "sidebar": "#0b1912", "card": "#0f2319", "border": "#1c3b2c", "text": "#e9fff4", "accent": "#22c55e"},
    },
    {
        "id": "crimson", "name": "Рубин", "mode": "Dark",
        "colors": {"bg": "#12080b", "sidebar": "#1a0c10", "card": "#221015", "border": "#3a1d26", "text": "#fff0f2", "accent": "#f43f5e"},
    },
]

def _hex_luma(h):
    c = QColor(h)
    if not c.isValid():
        return 0.0
    return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()

def _blend_hex(c1, c2, t):
    q1 = QColor(c1)
    q2 = QColor(c2)
    if not q1.isValid() or not q2.isValid():
        return c1
    r = int(q1.red() + (q2.red() - q1.red()) * t)
    g = int(q1.green() + (q2.green() - q1.green()) * t)
    b = int(q1.blue() + (q2.blue() - q1.blue()) * t)
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"

def _rgba_css(h, alpha):
    c = QColor(h)
    if not c.isValid():
        return h
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {int(alpha)})"

class WGoApp(QMainWindow, UpdaterMixin):
    _invoke_signal = pyqtSignal(object)

    def __init__(self):
        print(r"""██╗    ██╗ ██████╗  ██████╗ 
██║    ██║██╔════╝ ██╔═══██╗
██║ █╗ ██║██║  ███╗██║   ██║
██║███╗██║██║   ██║██║   ██║
╚███╔███╔╝╚██████╔╝╚██████╔╝
 ╚══╝╚══╝  ╚═════╝  ╚═════╝
 """)
        super().__init__()
        self._invoke_signal.connect(self._run_callback)
        self._alive = True
        self.WIN_W = 1020
        self.WIN_H = 610
        self._current_page_idx = 0
        self._page_anim = None
        self.setWindowTitle("WGo")
        self.setFixedSize(self.WIN_W, self.WIN_H)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowSystemMenuHint
        )

        self.current_version = CURRENT_VERSION
        self._update_url = UPDATE_URL
        self._download_url = DOWNLOAD_URL
        self._base_path = base_path
        self._wgo_dir = wgo_dir
        self.default_config = {
            "last_method_idx": 0, "last_method_name": "", "autostart": False, "auto_proxy": False,
            "auto_tg_process_proxy": False, "auto_dpi": False, "auto_dpi_method_idx": 0,
            "game_filter": False, "game_ports_start": "50000", "game_ports_end": "65535",
            "theme": "System", "accent_color": "#0ea5e9",
            "theme_preset": "system", "theme_colors": {}, "custom_themes": [],
            "theme_bg_image": "", "theme_bg_dim": 72,
            "minimize_to_tray": True, "minimize_action": "tray", "close_action": "quit",
            "close_on_exit": False, "disable_updates": False, "auto_update_db": True,
            "update_check_interval": 60, "fixed_tg_secret": False, "tg_secret": "",
            "tg_port": "1443", "dev_mode": False, "save_logs": False, "last_seen_version": "0.0.0",
            "no_animation": False, "no_logo_animation": False, "disable_seasonal": False, "log_font_size": "12",
            "disabled_services": [], "hidden_services": [], "services_order": [], "custom_sites": []
        }
        self.config = self.load_config()
        self.stats = load_stats()
        self.stats["app_launches"] += 1
        save_stats(self.stats)
        self.after(60000, self.track_work_time)

        self.temp_accent_color = self.config.get("accent_color", "#0ea5e9")
        self.whats_new_win = None
        self.last_seen_version = self.config.get("last_seen_version", "0.0.0")
        if parse_version(CURRENT_VERSION) > parse_version(self.last_seen_version):
            self.after(1000, self.show_whats_new)

        if os.path.exists(icon_path):
            try:
                self.setWindowIcon(QIcon(icon_path))
            except Exception:
                pass

        appearance_mode = self.config.get("theme", "System")
        if appearance_mode == "Glass":
            appearance_mode = "Dark"
            self.config["theme"] = "Dark"
        if appearance_mode not in ("Dark", "Light", "System"):
            appearance_mode = "Dark"
        self.appearance_mode = appearance_mode

        saved_preset = self.config.get("theme_preset")
        if not saved_preset:
            if appearance_mode == "Dark":
                saved_preset = "oled"
            elif appearance_mode == "Light":
                saved_preset = "light"
            else:
                saved_preset = "system"
            self.config["theme_preset"] = saved_preset
        self.temp_theme_preset = saved_preset
        raw_tc = self.config.get("theme_colors")
        self.temp_theme_colors = dict(raw_tc) if isinstance(raw_tc, dict) else {}
        if not self.temp_theme_colors and self.temp_theme_preset not in ("system",):
            p_def = self._find_theme_preset(self.temp_theme_preset)
            if p_def:
                self.temp_theme_colors = {k: p_def["colors"][k] for k in _THEME_COLOR_KEYS if k in p_def["colors"]}
        self.temp_bg_image = str(self.config.get("theme_bg_image", "") or "")
        try:
            self.temp_bg_dim = max(20, min(95, int(self.config.get("theme_bg_dim", 72))))
        except Exception:
            self.temp_bg_dim = 72
        self._pal_cache = None
        self._wp_raw_pix = None
        self._wp_scaled_pix = None
        self._wp_scaled_size = None
        self._wp_path_loaded = ""
        self._load_wallpaper(self.temp_bg_image)

        self.apply_tray_theme(appearance_mode)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"QMainWindow {{ background-color: {self.theme_color('bg')}; }}")

        self.default_border = "#2eb82e"
        self.update_border = "#f1c40f"
        self.active_border = "#e61212"
        self.hover_red = ("#ffe6e6", "#3a1919")
        self.hover_yellow = ("#fffbe6", "#3a3113")
        self.hover_green = ("#e6ffe6", "#173317")
        self.hover_blue = ("#e6faff", "#103a45")
        self.hover_gray = ("#e5e5e5", "#333333")

        self.winws_running = False
        self._stopping_winws = False
        self._winws_busy = False
        self._winws_busy_action = None
        self.dpi_process = None
        self.icon_image = None
        self.tg_running = False
        self.has_update = False
        self.port_occupied = False
        self.tg_proxy_active = False
        self.is_testing = False
        self.cancel_testing = False
        self.winws_restart_needed = False
        self.tg_restart_needed = False
        self.last_tg_status = None
        self.last_winws_status = None
        self.last_port_status = None
        self.new_version_url = ""
        self.settings_window = None
        self.credits_frame = None
        self.last_methods_mtime = 0
        self.easter_clicks = 0
        self.tray_icon = None
        self.is_animating = False
        self.warning_animating = False
        self._warning_visible = False

        self._win_action_to_ru = {
            "tray": "Свернуть в трей",
            "minimize": "Свернуть на панель задач",
            "quit": "Закрыть приложение",
            "none": "Ничего не делать"
        }
        self._win_action_from_ru = {v: k for k, v in self._win_action_to_ru.items()}
        self._ignore_minimize_event = False

        init_min_code = self.config.get("minimize_action")
        if init_min_code not in self._win_action_to_ru:
            init_min_code = "tray" if self.config.get("minimize_to_tray", True) else "minimize"
        init_close_code = self.config.get("close_action", "quit")
        if init_close_code not in self._win_action_to_ru:
            init_close_code = "quit"

        self.fixed_tg_secret_var = ObservableVar(self.config.get("fixed_tg_secret", False))
        self.tg_port_var = ObservableVar(str(self.config.get("tg_port", "1443")))
        self.tg_proc_was_running = False
        self.minimize_action_var = ObservableVar(self._win_action_to_ru[init_min_code])
        self.close_action_var = ObservableVar(self._win_action_to_ru[init_close_code])
        self.close_services_on_exit_var = ObservableVar(self.config.get("close_on_exit", False))
        self.disable_updates_var = ObservableVar(self.config.get("disable_updates", False))
        self.auto_update_db_var = ObservableVar(self.config.get("auto_update_db", True))
        self.update_interval_var = ObservableVar(str(self.config.get("update_check_interval", 60)))
        self.autostart_var = ObservableVar(self.config.get("autostart", False))
        self.auto_proxy_var = ObservableVar(self.config.get("auto_proxy", False))
        self.auto_tg_process_var = ObservableVar(self.config.get("auto_tg_process_proxy", False))

        self.load_methods()
        methods_list = list(self.methods.keys()) if self.methods else ["Нет методов"]
        auto_saved_idx = self.config.get("auto_dpi_method_idx", 0)
        initial_auto_method = methods_list[auto_saved_idx] if isinstance(auto_saved_idx, int) and 0 <= auto_saved_idx < len(methods_list) else methods_list[0]
        self.auto_dpi_var = ObservableVar(self.config.get("auto_dpi", False))
        self.auto_dpi_method_var = ObservableVar(initial_auto_method)
        self.game_filter_var = ObservableVar(self.config.get("game_filter", False))
        self.game_ports_start_var = ObservableVar(str(self.config.get("game_ports_start", "50000")))
        self.game_ports_end_var = ObservableVar(str(self.config.get("game_ports_end", "65535")))
        self.no_animation_var = ObservableVar(self.config.get("no_animation", False))
        self.no_logo_animation_var = ObservableVar(self.config.get("no_logo_animation", False))
        self.disable_seasonal_var = ObservableVar(self.config.get("disable_seasonal", False))
        self.disable_seasonal_var.trace_add("write", self._on_seasonal_toggle)
        self.log_font_size_var = ObservableVar(str(self.config.get("log_font_size", "12")))
        self.dev_mode_var = ObservableVar(self.config.get("dev_mode", False))
        self.save_logs_var = ObservableVar(self.config.get("save_logs", False))
        self._log_file_lock = threading.Lock()
        if self.config.get("save_logs", False):
            self._write_log_session_header()

        if isinstance(sys.stdout, StreamToLog):
            sys.stdout.app = self
        if isinstance(sys.stderr, StreamToLog):
            sys.stderr.app = self

        self.settings_map = {
            "autostart": self.autostart_var, "auto_proxy": self.auto_proxy_var,
            "auto_tg_process_proxy": self.auto_tg_process_var, "auto_dpi": self.auto_dpi_var,
            "auto_dpi_method_idx": self.auto_dpi_method_var,
            "game_filter": self.game_filter_var,
            "game_ports_start": self.game_ports_start_var, "game_ports_end": self.game_ports_end_var,
            "no_animation": self.no_animation_var, "no_logo_animation": self.no_logo_animation_var,
            "disable_seasonal": self.disable_seasonal_var,
            "log_font_size": self.log_font_size_var,
            "minimize_action": self.minimize_action_var,
            "close_action": self.close_action_var,
            "close_on_exit": self.close_services_on_exit_var, "disable_updates": self.disable_updates_var,
            "auto_update_db": self.auto_update_db_var,
            "update_check_interval": self.update_interval_var,
            "fixed_tg_secret": self.fixed_tg_secret_var, "tg_port": self.tg_port_var,
            "dev_mode": self.dev_mode_var, "save_logs": self.save_logs_var
        }

        self.setup_ui()
        self._apply_tooltip_style()
        self.apply_accent_color(self.temp_accent_color)
        self.log(f"WGo v{CURRENT_VERSION} успешно инициализирован")
        self.log(f"Загружено методов обхода DPI: {len(self.methods)}")
        os.chdir(base_path)

        if "--autostart" in sys.argv:
            self.log("Приложение запущено в фоне через автозагрузку")
            self.hide()
            self.create_tray_icon()
            self.after(1500, self.handle_autostart_actions)
        else:
            apply_dwm_titlebar_theme(self, self.is_dark())
            self.show()
            threading.Thread(target=self.monitor_loop, daemon=True).start()

        threading.Thread(target=self.auto_update_checker, daemon=True).start()
        threading.Thread(target=self.ping_checker, daemon=True).start()
        threading.Thread(target=self.network_speed_checker, daemon=True).start()
        threading.Thread(target=self.instance_listener, daemon=True).start()
        self.after(400, lambda: threading.Thread(target=_get_proxy_modules, daemon=True).start())
        self.after(4500, lambda: self.sync_cloud_database(include_methods=True, include_lists=True, silent=True) if self.auto_update_db_var.get() else None)

    def _find_theme_preset(self, pid):
        for p in THEME_PRESETS:
            if p["id"] == pid:
                return p
        for p in self.config.get("custom_themes", []):
            if isinstance(p, dict) and p.get("id") == pid:
                return p
        return None

    def is_new_year_season(self):
        lt = time.localtime()
        return (lt.tm_mon == 12 and lt.tm_mday >= 15) or (lt.tm_mon == 1 and lt.tm_mday <= 15)

    def is_seasonal_active(self):
        if not self.is_new_year_season():
            return False
        v = getattr(self, "disable_seasonal_var", None)
        return not (v is not None and bool(v.get()))

    def _on_seasonal_toggle(self):
        ov = getattr(self, "snow_overlay", None)
        if ov is not None:
            ov.sync_state()
        if hasattr(self, "logo_widget") and self.logo_widget:
            self.logo_widget.update()

    def _invalidate_palette(self):
        self._pal_cache = None

    def is_dark(self):
        tc = getattr(self, "temp_theme_colors", None)
        if tc and tc.get("bg"):
            return _hex_luma(tc["bg"]) < 128.0
        if self.appearance_mode == "Dark":
            return True
        if self.appearance_mode == "Light":
            return False
        return detect_system_dark()

    def get_palette(self):
        tc = getattr(self, "temp_theme_colors", None) or {}
        if tc.get("bg"):
            dark = _hex_luma(tc["bg"]) < 128.0
        else:
            dark = True if self.appearance_mode == "Dark" else (False if self.appearance_mode == "Light" else detect_system_dark())
        key = (dark, tuple((k, tc.get(k, "")) for k in _THEME_COLOR_KEYS))
        cached = getattr(self, "_pal_cache", None)
        if cached is not None and cached[0] == key:
            return cached[1]
        if dark:
            d_bg, d_sb, d_cd, d_br, d_tx = "#080808", "#0c0c0e", "#0c0c0e", "#1c1c21", "#ffffff"
        else:
            d_bg, d_sb, d_cd, d_br, d_tx = "#f2f2f2", "#e9e9ed", "#e9e9ed", "#d4d4dc", "#141418"
        bg = tc.get("bg") or d_bg
        sb = tc.get("sidebar") or d_sb
        cd = tc.get("card") or d_cd
        br = tc.get("border") or d_br
        tx = tc.get("text") or d_tx
        if dark:
            surface = _blend_hex(cd, "#ffffff", 0.055)
            surface_hover = _blend_hex(cd, "#ffffff", 0.115)
            surface_strong = _blend_hex(cd, "#ffffff", 0.175)
            track = _blend_hex(bg, "#000000", 0.25)
            nav_active = _blend_hex(sb, "#ffffff", 0.075)
            nav_hover = _blend_hex(sb, "#ffffff", 0.04)
            border_strong = _blend_hex(br, "#ffffff", 0.14)
            text_muted = _blend_hex(tx, cd, 0.45)
            text_dim = _blend_hex(tx, cd, 0.62)
        else:
            surface = _blend_hex(cd, "#ffffff", 0.72)
            surface_hover = _blend_hex(cd, "#000000", 0.055)
            surface_strong = _blend_hex(cd, "#000000", 0.105)
            track = _blend_hex(cd, "#000000", 0.03)
            nav_active = _blend_hex(sb, "#000000", 0.055)
            nav_hover = _blend_hex(sb, "#000000", 0.025)
            border_strong = _blend_hex(br, "#000000", 0.14)
            text_muted = _blend_hex(tx, cd, 0.42)
            text_dim = _blend_hex(tx, cd, 0.58)
        pal = {
            "bg": bg, "sidebar": sb, "card": cd, "border": br, "border_strong": border_strong,
            "sep": br, "text": tx, "text_muted": text_muted, "text_dim": text_dim,
            "surface": surface, "surface_hover": surface_hover, "surface_strong": surface_strong,
            "track": track, "nav_active": nav_active, "nav_hover": nav_hover,
        }
        self._pal_cache = (key, pal)
        return pal

    def theme_color(self, role):
        return self.get_palette().get(role)

    def has_wallpaper(self):
        pix = getattr(self, "_wp_raw_pix", None)
        return pix is not None and not pix.isNull()

    def _load_wallpaper(self, path):
        path = str(path or "").strip()
        if path == getattr(self, "_wp_path_loaded", ""):
            return
        self._wp_path_loaded = path
        self._wp_raw_pix = None
        self._wp_scaled_pix = None
        self._wp_scaled_size = None
        if not path or not os.path.exists(path):
            return
        try:
            img = QImage(path)
            if img.isNull():
                from PIL import Image
                im = Image.open(path).convert("RGBA")
                if im.width > 1400 or im.height > 900:
                    im.thumbnail((1400, 900), Image.Resampling.LANCZOS)
                raw = im.tobytes("raw", "RGBA")
                img = QImage(raw, im.width, im.height, im.width * 4, QImage.Format.Format_RGBA8888).copy()
            if not img.isNull():
                if img.width() > 1400 or img.height() > 900:
                    img = img.scaled(1400, 900, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                self._wp_raw_pix = QPixmap.fromImage(img)
        except Exception:
            self._wp_raw_pix = None

    def _get_scaled_wallpaper(self, rw, rh):
        if not self.has_wallpaper():
            return None
        if self._wp_scaled_pix is not None and self._wp_scaled_size == (rw, rh):
            return self._wp_scaled_pix
        scaled = self._wp_raw_pix.scaled(
            rw, rh, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
        )
        cx = max(0, (scaled.width() - rw) // 2)
        cy = max(0, (scaled.height() - rh) // 2)
        cropped = scaled.copy(cx, cy, rw, rh)
        self._wp_scaled_pix = cropped
        self._wp_scaled_size = (rw, rh)
        return cropped

    def paint_wallpaper_slice(self, painter, widget, w, h):
        root = getattr(self, "root_widget", None)
        rw = root.width() if root is not None and root.width() > 10 else self.WIN_W
        rh = root.height() if root is not None and root.height() > 10 else self.WIN_H
        pix = self._get_scaled_wallpaper(rw, rh)
        if pix is None or pix.isNull():
            painter.fillRect(0, 0, w, h, QColor(self.theme_color("bg")))
            return
        if root is not None and widget is not root:
            off = widget.mapTo(root, QPoint(0, 0))
            painter.drawPixmap(0, 0, pix, off.x(), off.y(), w, h)
        else:
            painter.drawPixmap(0, 0, pix)
        bg = QColor(self.theme_color("bg"))
        dim_a = int(255 * max(0.0, min(0.95, getattr(self, "temp_bg_dim", 72) / 100.0)))
        painter.fillRect(0, 0, w, h, QColor(bg.red(), bg.green(), bg.blue(), dim_a))

    def tc(self, val):
        pal = self.get_palette()
        wp = self.has_wallpaper()
        if isinstance(val, str) and val.startswith("@"):
            role = val[1:]
            if role == "sidebar" and wp:
                return _rgba_css(pal["sidebar"], 226)
            if role == "card" and wp:
                return _rgba_css(pal["card"], 212)
            return pal.get(role, pal["bg"])
        if isinstance(val, tuple) and len(val) == 2:
            custom = bool(getattr(self, "temp_theme_colors", None)) or wp
            if custom:
                lt, dk = val[0].lower() if isinstance(val[0], str) else "", val[1].lower() if isinstance(val[1], str) else ""
                if dk == "#080808" and lt == "#f2f2f2":
                    return pal["bg"]
                if dk in ("#0c0c0e", "#121212") and lt in ("#e9e9ed", "#e8e8e8", "#ffffff"):
                    return _rgba_css(pal["card"], 212) if wp else pal["card"]
                if dk in ("#1c1c21", "#1a1a1e", "#1f1f1f", "#22222b", "#1d1d25", "#2a2a2a", "#1a1a20") and lt in ("#d4d4dc", "#d4d4da", "#d1d1d1", "#ccccd6", "#c0c0c0", "#dadae2"):
                    return pal["border"]
                if dk in ("#15151a", "#1a1a1a", "#141419", "#111116", "#1b1b23") and lt in ("#ffffff", "#dcdcdc", "#e0e0e8", "#e5e5e5", "#dcdce4"):
                    return pal["surface"]
                if dk in ("#252525", "#1a1a20", "#17171b", "#1a1a22", "#262632") and lt in ("#cfcfcf", "#e8e8e8", "#dcdce2", "#e6e6ec", "#d0d0dc"):
                    return pal["surface_hover"]
                if dk in ("#ffffff", "#f4f4f6", "#e4e4ee", "#dce4ee") and lt in ("#000000", "#1a1a1a", "#18181b"):
                    return pal["text"]
            return val[1] if self.is_dark() else val[0]
        return val

    def _run_callback(self, fn):
        if not self._alive:
            return
        try:
            fn()
        except Exception:
            pass

    def after(self, ms, fn):
        if not self._alive:
            return
        try:
            if ms <= 0:
                self._invoke_signal.emit(fn)
            else:
                def _schedule():
                    if self._alive:
                        QTimer.singleShot(int(ms), lambda: self._run_callback(fn))
                self._invoke_signal.emit(_schedule)
        except RuntimeError:
            pass

    def _run_window_action(self, action_code, from_minimize=False):
        if action_code == "tray":
            QTimer.singleShot(0, lambda: self.withdraw_to_tray(force=True))
        elif action_code == "quit":
            QTimer.singleShot(0, self.quit_app)
        elif action_code == "minimize":
            if not from_minimize:
                self._ignore_minimize_event = True
                self.showMinimized()
                QTimer.singleShot(200, lambda: setattr(self, "_ignore_minimize_event", False))
        elif action_code == "none":
            if from_minimize:
                QTimer.singleShot(0, self.showNormal)

    def nativeEvent(self, eventType, message):
        try:
            if eventType == b"windows_generic_MSG":
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0112 and (msg.wParam & 0xFFF0) == 0xF020:
                    code = self._win_action_from_ru.get(self.minimize_action_var.get(), "tray")
                    if code == "none":
                        return True, 0
                    if code in ("tray", "quit"):
                        self._run_window_action(code, from_minimize=True)
                        return True, 0
        except Exception:
            pass
        return False, 0

    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange:
            if self.isMinimized() and not getattr(self, "_ignore_minimize_event", False):
                code = self._win_action_from_ru.get(self.minimize_action_var.get(), "tray")
                self._run_window_action(code, from_minimize=True)
        super().changeEvent(event)

    def closeEvent(self, event):
        event.ignore()
        code = self._win_action_from_ru.get(self.close_action_var.get(), "quit")
        self._run_window_action(code, from_minimize=False)

    def animate_panel(self, panel, show=True, direction="left"):
        w, h = self.width(), self.height()
        if getattr(self, "no_animation_var", None) and self.no_animation_var.get():
            if show:
                panel.setGeometry(0, 0, w, h)
                panel.show()
                panel.raise_()
            else:
                panel.hide()
            return

        if getattr(self, "is_animating", False):
            return
        self.is_animating = True

        if direction == "left":
            start_x = -w if show else 0
            target_x = 0 if show else -w
        else:
            start_x = w if show else 0
            target_x = 0 if show else w

        if show:
            panel.setGeometry(start_x, 0, w, h)
            panel.show()
            panel.raise_()

        total_steps = 18
        state = {"step": 1}

        def step():
            if not self._alive:
                self.is_animating = False
                return
            try:
                cur = state["step"]
                if cur <= total_steps:
                    progress = cur / total_steps
                    smooth = progress * progress * (3 - 2 * progress)
                    cur_x = int(round(start_x + (target_x - start_x) * smooth))
                    panel.setGeometry(cur_x, 0, w, h)
                    state["step"] = cur + 1
                    QTimer.singleShot(13, step)
                else:
                    if not show:
                        panel.hide()
                    else:
                        panel.setGeometry(0, 0, w, h)
                    self.is_animating = False
            except RuntimeError:
                self.is_animating = False

        step()

    def network_speed_checker(self):
        last_io = psutil.net_io_counters()
        while self._alive:
            time.sleep(1)
            if not self._alive:
                break
            current_io = psutil.net_io_counters()
            dl_speed_bits = max(0, (current_io.bytes_recv - last_io.bytes_recv) * 8)
            ul_speed_bits = max(0, (current_io.bytes_sent - last_io.bytes_sent) * 8)
            last_io = current_io
            try:
                if dl_speed_bits > 1048576:
                    dl_str = f"↓ {dl_speed_bits / 1048576:.1f} Mbit/s"
                else:
                    dl_str = f"↓ {dl_speed_bits / 1024:.0f} Kbit/s"
                if ul_speed_bits > 1048576:
                    ul_str = f"↑ {ul_speed_bits / 1048576:.1f} Mbit/s"
                else:
                    ul_str = f"↑ {ul_speed_bits / 1024:.0f} Kbit/s"
                self.after(0, lambda d=dl_str, u=ul_str: self.network_speed_label.configure(text=f"{d}  {u}"))
            except Exception:
                break

    def update_update_settings_state(self, *args):
        enabled = not self.disable_updates_var.get()
        state = "normal" if enabled else "disabled"
        lbl_color = "#888888" if enabled else ("#b5b5b5", "#3a3a3a")
        txt_color = ("#1a1a1a", "#ffffff") if enabled else ("#a0a0a0", "#444444")
        if hasattr(self, 'update_interval_lbl') and self.update_interval_lbl:
            self.update_interval_lbl.configure(text_color=lbl_color)
        if hasattr(self, 'update_interval_entry') and self.update_interval_entry:
            self.update_interval_entry.configure(state=state, text_color=txt_color)
        self._refresh_trees()

    def handle_autostart_actions(self):
        self.load_methods()
        if self.auto_proxy_var.get() and not self.tg_proxy_active:
            self.toggle_tg()
        if self.auto_dpi_var.get():
            method = self.auto_dpi_method_var.get()
            if method not in self.methods and self.methods:
                idx = self.config.get("auto_dpi_method_idx", 0)
                keys = list(self.methods.keys())
                method = keys[idx] if isinstance(idx, int) and 0 <= idx < len(keys) else keys[0]
            if method in self.methods:
                self.method_var.set(method)
                self.toggle_winws(force_start=True)
            else:
                self.log(f"Ошибка автозапуска DPI: метод '{method}' не найден", tag="error")
        threading.Thread(target=self.monitor_loop, daemon=True).start()

    def setup_ui(self):
        bg_color = ("#f2f2f2", "#080808")
        sidebar_bg = ("#e9e9ed", "#0c0c0e")
        sep_color = ("#d4d4da", "#1a1a1e")
        card_color = ("#e9e9ed", "#0c0c0e")
        text_color = ("#000000", "#ffffff")
        border_color = ("#d4d4dc", "#1c1c21")
        log_bg = ("#ffffff", "#0c0c0e")
        hover_color = ("#ffffff", "#15151a")

        self._service_defs = [
            {"id": "youtube", "title": "YouTube", "color": "#ff0033", "domain": "youtube.com",
             "url": "https://www.youtube.com",
             "probe_urls": ["https://www.youtube.com", "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg", "https://youtu.be", "https://youtubei.googleapis.com"],
             "logo_urls": ["https://favicon.yandex.net/favicon/v2/https://youtube.com?size=120&stub=1", "https://www.google.com/s2/favicons?domain=youtube.com&sz=128"],
             "domains": ["youtube.com", "youtu.be", "googlevideo.com", "ytimg.com", "ggpht.com", "youtubei.googleapis.com"]},
            {"id": "discord", "title": "Discord", "color": "#5865F2", "domain": "discord.com",
             "url": "https://discord.com",
             "probe_urls": ["https://discord.com", "https://gateway.discord.gg", "https://cdn.discordapp.com"],
             "logo_urls": ["https://favicon.yandex.net/favicon/v2/https://discord.com?size=120&stub=1", "https://www.google.com/s2/favicons?domain=discord.com&sz=128"],
             "domains": ["discord.com", "discordapp.com", "discord.gg", "discordapp.net", "discord.media", "discordcdn.com"]},
            {"id": "telegram", "title": "Telegram", "color": "#24A1DE", "domain": "telegram.org",
             "url": "https://telegram.org",
             "probe_urls": ["https://api.telegram.org"],
             "logo_urls": ["https://favicon.yandex.net/favicon/v2/https://telegram.org?size=120&stub=1", "https://telegram.org/img/t_logo.png"],
             "domains": []},
            {"id": "twitch", "title": "Twitch", "color": "#9146FF", "domain": "twitch.tv",
             "url": "https://www.twitch.tv",
             "probe_urls": ["https://www.twitch.tv", "https://static-cdn.jtvnw.net"],
             "logo_urls": ["https://www.google.com/s2/favicons?domain=twitch.tv&sz=128", "https://favicon.yandex.net/favicon/v2/https://twitch.tv?size=120&stub=1"],
             "domains": ["twitch.tv", "ttvnw.net", "jtvnw.net"]},
            {"id": "soundcloud", "title": "SoundCloud", "color": "#ff5500", "domain": "soundcloud.com",
             "url": "https://soundcloud.com",
             "probe_urls": ["https://soundcloud.com", "https://a-v2.sndcdn.com"],
             "logo_urls": ["https://favicon.yandex.net/favicon/v2/https://soundcloud.com?size=120&stub=1", "https://www.google.com/s2/favicons?domain=soundcloud.com&sz=128"],
             "round_logo": True,
             "domains": ["soundcloud.com", "sndcdn.com"]},
            {"id": "x", "title": "X (Twitter)", "color": "#e4e4e7", "domain": "x.com",
             "url": "https://x.com",
             "probe_urls": ["https://x.com", "https://abs.twimg.com"],
             "logo_urls": ["https://www.google.com/s2/favicons?domain=x.com&sz=128", "https://favicon.yandex.net/favicon/v2/https://x.com?size=120&stub=1"],
             "round_logo": True,
             "domains": ["x.com", "twitter.com", "twimg.com", "t.co"]},
            {"id": "github", "title": "GitHub", "color": "#8b949e", "domain": "github.com",
             "url": "https://github.com",
             "probe_urls": ["https://github.com", "https://raw.githubusercontent.com"],
             "logo_urls": ["https://img.icons8.com/glyph-neue/128/ffffff/github.png", "https://www.google.com/s2/favicons?domain=github.com&sz=128"],
             "invert_in_light": True,
             "domains": ["github.com", "githubusercontent.com", "githubassets.com"]},
        ]

        self.root_widget = WallpaperRootFrame(self, self, fg_color="@bg")
        self.setCentralWidget(self.root_widget)

        self.root_lay = QHBoxLayout(self.root_widget)
        self.root_lay.setContentsMargins(0, 0, 0, 0)
        self.root_lay.setSpacing(0)

        self.sidebar = RoundedFrame(self, self.root_widget, fg_color="@sidebar", corner_radius=0)
        self.sidebar.setFixedWidth(204)
        sb_lay = QVBoxLayout(self.sidebar)
        sb_lay.setContentsMargins(14, 16, 14, 16)
        sb_lay.setSpacing(4)

        self.logo_widget = WGoLogoWidget(self, accent_color=self.temp_accent_color, parent=self.sidebar)
        self.logo_widget.clicked.connect(self.open_secret_image)
        sb_lay.addWidget(self.logo_widget)
        sb_lay.addSpacing(4)
        sb_top_sep = RoundedFrame(self, self.sidebar, fg_color=sep_color)
        sb_top_sep.setFixedHeight(1)
        sb_lay.addWidget(sb_top_sep)
        sb_lay.addSpacing(12)

        self.nav_buttons = {}
        for idx, text, kind, ic_path, act_ic in [
            (0, "Главная", "home", nav_home_icon_path, None),
            (1, "Свой метод", "tune", nav_method_icon_path, None),
            (2, "Сайты", "sites", nav_sites_icon_path, None),
            (3, "Диагностика", "diag", nav_diag_icon_path, None),
            (4, "Логи", "logs", nav_logs_icon_path, None),
        ]:
            btn = SidebarNavButton(
                self, text, icon_kind=kind, icon_path=ic_path,
                accent_color=self.temp_accent_color, active_icon_color=act_ic,
                parent=self.sidebar, height=40, corner_radius=10
            )
            btn.clicked.connect(lambda i=idx: self.switch_page(i))
            sb_lay.addWidget(btn)
            self.nav_buttons[idx] = btn

        sb_lay.addStretch(1)

        for idx, text, kind, ic_path, act_ic in [
            (5, "WGo Team", "heart", heart_icon_path, "#e63946"),
            (6, "Настройки", "gear", gear_icon_path, None),
        ]:
            btn = SidebarNavButton(
                self, text, icon_kind=kind, icon_path=ic_path,
                accent_color=self.temp_accent_color, active_icon_color=act_ic,
                parent=self.sidebar, height=38, corner_radius=10
            )
            btn.clicked.connect(lambda i=idx: self.switch_page(i))
            sb_lay.addWidget(btn)
            self.nav_buttons[idx] = btn

        sb_lay.addSpacing(8)
        sb_sep = RoundedFrame(self, self.sidebar, fg_color=sep_color)
        sb_sep.setFixedHeight(1)
        sb_lay.addWidget(sb_sep)
        sb_lay.addSpacing(8)

        discord_qicon = None
        if os.path.exists(discord_icon_path):
            try:
                qimg = QImage(discord_icon_path)
                if not qimg.isNull():
                    if qimg.width() > 64 or qimg.height() > 64:
                        qimg = qimg.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    qimg = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
                    w_i, h_i = qimg.width(), qimg.height()
                    min_x, min_y, max_x, max_y = w_i, h_i, -1, -1
                    for y in range(h_i):
                        for x in range(w_i):
                            if qimg.pixelColor(x, y).alpha() > 0:
                                if x < min_x: min_x = x
                                if y < min_y: min_y = y
                                if x > max_x: max_x = x
                                if y > max_y: max_y = y
                    if max_x >= min_x and max_y >= min_y:
                        qimg = qimg.copy(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)
                    qimg = qimg.scaled(18, 14, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    discord_qicon = QIcon(QPixmap.fromImage(qimg))
            except Exception:
                discord_qicon = None

        foot_top = QHBoxLayout()
        foot_top.setContentsMargins(2, 0, 2, 0)
        foot_top.setSpacing(4)
        self.discord_btn = StyledButton(
            self, text=" Discord" if discord_qicon else "Discord",
            command=lambda: _open_url(DISCORD_LINK),
            parent=self.sidebar, fg_color="transparent", border_width=0,
            hover_color=("#dcdce2", "#17171b"), text_color="#5865F2",
            font_spec=("Segoe UI Black", 13), height=28,
            width=96 if discord_qicon else 72, corner_radius=7
        )
        if discord_qicon:
            self.discord_btn.setIcon(discord_qicon)
            self.discord_btn.setIconSize(QSize(18, 14))
        self.discord_btn.setToolTip("Discord-сервер WGo")
        foot_top.addWidget(self.discord_btn)
        foot_top.addStretch(1)

        self.ver_label = ThemedLabel(
            self, f"v{CURRENT_VERSION}", self.sidebar,
            font_spec=("Segoe UI", 12, "bold"), text_color=("#666670", "#767682"),
            align=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, cursor="hand2"
        )
        self.ver_label.setToolTip("Показать список изменений")
        self.ver_label.clicked.connect(self.show_whats_new)
        foot_top.addWidget(self.ver_label)
        sb_lay.addLayout(foot_top)

        self.root_lay.addWidget(self.sidebar)

        self.sidebar_sep = RoundedFrame(self, self.root_widget, fg_color=sep_color)
        self.sidebar_sep.setFixedWidth(1)
        self.root_lay.addWidget(self.sidebar_sep)

        self.main_stack = SlidingStackedWidget(self, self.root_widget, orientation="vertical", duration_ms=185, bg_color=bg_color)
        self.main_stack.setStyleSheet("background: transparent;")

        self.home_page = QWidget(self.main_stack)
        self.home_page.setStyleSheet("background: transparent;")
        home_lay = QVBoxLayout(self.home_page)
        home_lay.setContentsMargins(22, 20, 22, 20)
        home_lay.setSpacing(16)

        cards_row = QHBoxLayout()
        cards_row.setContentsMargins(0, 0, 0, 0)
        cards_row.setSpacing(16)

        self.tg_card = RoundedFrame(self, self.home_page, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=20)
        tg_lay = QVBoxLayout(self.tg_card)
        tg_lay.setContentsMargins(20, 16, 20, 16)
        tg_lay.setSpacing(0)

        tg_hdr = QHBoxLayout()
        tg_hdr.setContentsMargins(0, 0, 0, 4)
        tg_hdr.addWidget(ThemedLabel(self, "Прокси Telegram", self.tg_card, font_spec=("Segoe UI", 14, "bold"), text_color="#888888"))
        tg_hdr.addStretch()

        self.tg_ping_label = ThemedLabel(self, "-- ms", self.tg_card, font_spec=("Segoe UI", 11), text_color="#555555")
        tg_hdr.addWidget(self.tg_ping_label)
        tg_hdr.addSpacing(8)

        self.tg_status_badge = ThemedLabel(
            self, "ОФФЛАЙН", self.tg_card, font_spec=("Segoe UI", 11, "bold"),
            fg_color=hover_color, text_color="#ff4b4b", corner_radius=6,
            align=Qt.AlignmentFlag.AlignCenter
        )
        self.tg_status_badge.setFixedSize(78, 26)
        tg_hdr.addWidget(self.tg_status_badge)
        tg_lay.addLayout(tg_hdr)

        tg_lay.addSpacing(10)
        self.tg_addr_box = RoundedFrame(self, self.tg_card, fg_color=hover_color, corner_radius=10)
        self.tg_addr_box.setFixedHeight(38)
        ta_lay = QHBoxLayout(self.tg_addr_box)
        ta_lay.setContentsMargins(14, 0, 12, 0)
        ta_lay.setSpacing(6)
        self.tg_addr_label = ThemedLabel(
            self, f"127.0.0.1:{self.get_tg_port()}", self.tg_addr_box,
            font_spec=("Consolas", 13), text_color=text_color
        )
        ta_lay.addWidget(self.tg_addr_label)
        ta_lay.addStretch()
        ta_lay.addWidget(ThemedLabel(self, "MTProto", self.tg_addr_box, font_spec=("Segoe UI", 11, "bold"), text_color="#666670"))
        tg_lay.addWidget(self.tg_addr_box)

        tg_lay.addSpacing(6)
        tg_btn_row = QHBoxLayout()
        tg_btn_row.setContentsMargins(0, 0, 0, 6)
        tg_btn_row.setSpacing(4)
        self.btn_link_tg = StyledButton(
            self, text="Открыть в Telegram", command=self.open_tg_link, parent=self.tg_card,
            fg_color="transparent", text_color="#555555", hover_color=self.hover_gray,
            height=28, font_spec=("Segoe UI", 13), corner_radius=6
        )
        self.btn_link_tg.setToolTip("Подключить прокси в Telegram (работает, если ключ уже создан)")
        tg_btn_row.addWidget(self.btn_link_tg, 3)

        self.btn_copy_tg_home = StyledButton(
            self, text="Скопировать", command=self.copy_tg_link, parent=self.tg_card,
            fg_color="transparent", text_color="#555555", hover_color=self.hover_gray,
            height=28, font_spec=("Segoe UI", 13), corner_radius=6
        )
        self.btn_copy_tg_home.setToolTip("Скопировать ссылку MTProto в буфер обмена")
        tg_btn_row.addWidget(self.btn_copy_tg_home, 2)
        tg_lay.addLayout(tg_btn_row)

        tg_lay.addSpacing(4)
        self.btn_tg = StyledButton(
            self, text="ЗАПУСТИТЬ", command=self.toggle_tg, parent=self.tg_card,
            fg_color="transparent", hover_color=("#f0f9ff", "#1a1a1f"),
            border_width=2, border_color="#00d4ff", text_color="#00d4ff",
            height=44, font_spec=("Segoe UI", 15, "bold"), corner_radius=12
        )
        tg_lay.addWidget(self.btn_tg)
        cards_row.addWidget(self.tg_card, 1)

        self.dpi_card = RoundedFrame(self, self.home_page, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=20)
        dpi_lay = QVBoxLayout(self.dpi_card)
        dpi_lay.setContentsMargins(20, 16, 20, 16)
        dpi_lay.setSpacing(0)

        dpi_hdr = QHBoxLayout()
        dpi_hdr.setContentsMargins(0, 0, 0, 4)
        dpi_hdr.addWidget(ThemedLabel(self, "Обход DPI", self.dpi_card, font_spec=("Segoe UI", 14, "bold"), text_color="#888888"))
        dpi_hdr.addStretch()

        self.network_speed_label = ThemedLabel(self, "↓ 0 Kbit/s  ↑ 0 Kbit/s", self.dpi_card, font_spec=("Segoe UI", 11), text_color="#555555")
        dpi_hdr.addWidget(self.network_speed_label)
        dpi_hdr.addSpacing(8)

        self.dpi_status_badge = ThemedLabel(
            self, "ОФФЛАЙН", self.dpi_card, font_spec=("Segoe UI", 11, "bold"),
            fg_color=hover_color, text_color="#ff4b4b", corner_radius=6,
            align=Qt.AlignmentFlag.AlignCenter
        )
        self.dpi_status_badge.setFixedSize(78, 26)
        dpi_hdr.addWidget(self.dpi_status_badge)
        dpi_lay.addLayout(dpi_hdr)

        methods_list = list(self.methods.keys()) if self.methods else ["Нет методов"]
        saved_name = self.config.get("last_method_name", "")
        saved_idx = self.config.get("last_method_idx", 0)
        if saved_name and saved_name in methods_list:
            initial_method = saved_name
        elif isinstance(saved_idx, int) and 0 <= saved_idx < len(methods_list):
            initial_method = methods_list[saved_idx]
        else:
            initial_method = methods_list[0]
        self.method_var = ObservableVar(initial_method)

        dpi_lay.addSpacing(10)
        self.method_menu = OptionMenuWidget(
            self, values=self._get_method_dropdown_values(), variable=self.method_var, command=self.on_method_change,
            parent=self.dpi_card, fg_color=hover_color, text_color=text_color,
            button_color="#2eb82e", button_hover_color="#248f24", corner_radius=10, height=38
        )
        dpi_lay.addWidget(self.method_menu)

        dpi_lay.addSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 6)
        btn_row.setSpacing(4)

        self.btn_random = StyledButton(
            self, text="Случайный", command=self.set_random_method, parent=self.dpi_card,
            fg_color="transparent", text_color="#555555", hover_color=self.hover_gray,
            height=28, font_spec=("Segoe UI", 13), corner_radius=6
        )
        self.btn_random.setToolTip("Выбрать случайный метод из списка")
        btn_row.addWidget(self.btn_random, 1)

        self.btn_tune = StyledButton(
            self, text="Авто-подбор", command=self.auto_tune_methods, parent=self.dpi_card,
            fg_color="transparent", text_color="#555555", hover_color=self.hover_gray,
            height=28, font_spec=("Segoe UI", 13), corner_radius=6
        )
        self.btn_tune.setToolTip("Проверить все методы и выбрать лучший")
        btn_row.addWidget(self.btn_tune, 1)

        self.btn_share_method = StyledButton(
            self, text="Поделиться", command=self.share_current_method, parent=self.dpi_card,
            fg_color="transparent", text_color="#555555", hover_color=self.hover_gray,
            height=28, font_spec=("Segoe UI", 13), corner_radius=6
        )
        self.btn_share_method.setToolTip("Скопировать код текущего метода для друга")
        btn_row.addWidget(self.btn_share_method, 1)
        dpi_lay.addLayout(btn_row)

        dpi_lay.addSpacing(4)
        self.btn_wgo = StyledButton(
            self, text="ЗАПУСТИТЬ", command=self.toggle_winws, parent=self.dpi_card,
            fg_color="transparent", hover_color=("#f0fff0", "#1a1f1a"),
            border_width=2, border_color="#2eb82e", text_color="#2eb82e",
            height=44, font_spec=("Segoe UI", 15, "bold"), corner_radius=12
        )
        dpi_lay.addWidget(self.btn_wgo)
        cards_row.addWidget(self.dpi_card, 1)

        home_lay.addLayout(cards_row)

        self.services_card = RoundedFrame(self, self.home_page, fg_color=sidebar_bg, border_color=border_color, border_width=1, corner_radius=20)
        srv_lay = QVBoxLayout(self.services_card)
        srv_lay.setContentsMargins(20, 16, 20, 18)
        srv_lay.setSpacing(14)

        srv_hdr = QHBoxLayout()
        srv_hdr.setContentsMargins(0, 0, 0, 0)
        srv_hdr.setSpacing(8)
        srv_hdr.addWidget(ThemedLabel(self, "Сервисы", self.services_card, font_spec=("Segoe UI", 15, "bold"), text_color=text_color))
        srv_hdr.addStretch(1)

        self.drop_zone_tune = DropZoneWidget(self, "Быстрый подбор", tone="accent", parent=self.services_card, width=146, height=30)
        self.drop_zone_tune.hide()
        srv_hdr.addWidget(self.drop_zone_tune)

        self.drop_zone_remove = DropZoneWidget(self, "Убрать с Главной", tone="danger", parent=self.services_card, width=152, height=30)
        self.drop_zone_remove.hide()
        srv_hdr.addWidget(self.drop_zone_remove)

        self.btn_probe_services = StyledButton(
            self, text="Проверить доступность", command=self.probe_all_services, parent=self.services_card,
            fg_color="transparent", border_width=1, border_color=("#c8c8d2", "#26262f"),
            text_color=("#33333a", "#c8c8d2"), hover_color=("#e6e6ec", "#1a1a21"),
            height=30, width=168, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        srv_hdr.addWidget(self.btn_probe_services)
        srv_lay.addLayout(srv_hdr)

        self.services_scroll = SmoothScrollArea(self, self.services_card, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        self.services_grid = SmoothServicesGrid(self, cols=6, tile_w=110, tile_h=104, gap=10, parent=self.services_scroll)
        self.services_scroll.setWidget(self.services_grid)
        srv_lay.addWidget(self.services_scroll, 1)
        home_lay.addWidget(self.services_card, 1)

        self._drag_ghost = None
        self._drag_sid = None
        self._drag_offset = QPoint(55, 52)
        self._drag_initial_order = []
        self._ghost_anim_gen = 0
        self.service_tiles = {}
        self._rebuild_services_grid()
        self._update_services_counter()
        self.after(250, self._ensure_service_logos_async)
        self.main_stack.addWidget(self.home_page)

        self.custom_method_page = self._build_custom_method_page(card_color, border_color, hover_color, text_color)
        self.main_stack.addWidget(self.custom_method_page)

        self.sites_page = self._build_sites_page(card_color, border_color, hover_color, text_color)
        self.main_stack.addWidget(self.sites_page)

        self.diag_page = self._build_diag_page(card_color, border_color, hover_color, text_color)
        self.main_stack.addWidget(self.diag_page)

        self.logs_page = QWidget(self.main_stack)
        self.logs_page.setStyleSheet("background: transparent;")
        lp_lay = QVBoxLayout(self.logs_page)
        lp_lay.setContentsMargins(22, 20, 22, 20)
        lp_lay.setSpacing(12)

        lp_hdr = QHBoxLayout()
        lp_hdr.setContentsMargins(2, 0, 2, 0)
        lp_hdr.addWidget(ThemedLabel(self, "Логи событий", self.logs_page, font_spec=("Segoe UI", 18, "bold"), text_color=text_color))
        lp_hdr.addStretch(1)
        lp_lay.addLayout(lp_hdr)

        self.log_container = LogContainerFrame(self, self.logs_page, fg_color=log_bg, border_color=border_color, border_width=1, corner_radius=18)
        log_lay = QVBoxLayout(self.log_container)
        log_lay.setContentsMargins(10, 10, 10, 10)

        try:
            init_font_size = max(8, min(20, int(self.config.get("log_font_size", 12))))
        except Exception:
            init_font_size = 12
        self.log_box = SmoothLogTextEdit(self, self.log_container)
        self.log_box.setFont(make_font("Consolas", init_font_size))
        log_lay.addWidget(self.log_box)

        self.log_btn_frame = QWidget(self.log_container)
        self.log_btn_frame.setStyleSheet("background: transparent;")
        lbf_lay = QHBoxLayout(self.log_btn_frame)
        lbf_lay.setContentsMargins(0, 0, 0, 0)
        lbf_lay.setSpacing(5)

        self.btn_copy_log = StyledButton(
            self, text="Копировать", command=self.copy_logs, parent=self.log_btn_frame,
            width=100, height=28, font_spec=("Segoe UI", 12, "bold"),
            fg_color=card_color, border_width=1, border_color=border_color,
            text_color="#888888", hover_color=hover_color, corner_radius=8
        )
        lbf_lay.addWidget(self.btn_copy_log)

        self.btn_clear_log = StyledButton(
            self, text="Очистить", command=self.clear_logs, parent=self.log_btn_frame,
            width=90, height=28, font_spec=("Segoe UI", 12, "bold"),
            fg_color=card_color, border_width=1, border_color=border_color,
            text_color="#888888", hover_color=hover_color, corner_radius=8
        )
        lbf_lay.addWidget(self.btn_clear_log)
        self.log_container.set_overlay_buttons(self.log_btn_frame)
        lp_lay.addWidget(self.log_container, 1)
        self.main_stack.addWidget(self.logs_page)

        self.credits_slot = QWidget(self.main_stack)
        self.credits_slot.setStyleSheet("background: transparent;")
        self.credits_slot_lay = QVBoxLayout(self.credits_slot)
        self.credits_slot_lay.setContentsMargins(0, 0, 0, 0)
        self.credits_slot_lay.setSpacing(0)
        self.main_stack.addWidget(self.credits_slot)

        self.settings_slot = QWidget(self.main_stack)
        self.settings_slot.setStyleSheet("background: transparent;")
        self.settings_slot_lay = QVBoxLayout(self.settings_slot)
        self.settings_slot_lay.setContentsMargins(0, 0, 0, 0)
        self.settings_slot_lay.setSpacing(0)
        self.main_stack.addWidget(self.settings_slot)

        self.root_lay.addWidget(self.main_stack, 1)

        self._log_entries = []
        self._log_tag_colors = {
            "time": ("#888888", "#555555"),
            "error": ("#dc2626", "#ff4b4b"),
            "success": ("#15803d", "#2eb82e"),
            "warn": ("#b45309", "#f1c40f"),
            "info": ("#0284c7", "#00d4ff"),
            "default": ("#27272a", "#cccccc")
        }

        self.nav_buttons[0].set_active(True)
        self._setup_update_toast()
        self.snow_overlay = SnowOverlayWidget(self, parent=self.root_widget)
        self.snow_overlay.setGeometry(0, 0, self.WIN_W, self.WIN_H)
        self.snow_overlay.sync_state()

    def _setup_update_toast(self):
        self._toast_visible = False
        self._toast_dismissed_ver = None
        self.update_toast = RoundedFrame(
            self, self.root_widget,
            fg_color=("#e9e9ed", "#0c0c0e"), border_color="#f1c40f",
            border_width=1, corner_radius=14
        )
        self.update_toast.setFixedSize(336, 70)
        tl = QHBoxLayout(self.update_toast)
        tl.setContentsMargins(14, 10, 10, 10)
        tl.setSpacing(10)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(2)
        self.toast_title_lbl = ThemedLabel(
            self, "Вышло обновление WGo", self.update_toast,
            font_spec=("Segoe UI", 13, "bold"), text_color=("#111111", "#ffffff")
        )
        self.toast_sub_lbl = ThemedLabel(
            self, "Скачивание в фоне...", self.update_toast,
            font_spec=("Segoe UI", 11), text_color=("#666670", "#9a9aa6")
        )
        txt_col.addWidget(self.toast_title_lbl)
        txt_col.addWidget(self.toast_sub_lbl)
        tl.addLayout(txt_col, 1)

        self.toast_action_btn = StyledButton(
            self, text="Обновить", command=self.open_update_link, parent=self.update_toast,
            fg_color="transparent", border_width=1, border_color="#f1c40f",
            text_color="#f1c40f", hover_color=self.hover_yellow,
            height=30, width=88, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        tl.addWidget(self.toast_action_btn)

        self.toast_close_btn = StyledButton(
            self, text="×", command=self._dismiss_update_toast, parent=self.update_toast,
            fg_color="transparent", border_width=0, text_color="#777780",
            hover_color=("#e8e8ee", "#24242c"), height=26, width=26,
            font_spec=("Segoe UI", 15, "bold"), corner_radius=7
        )
        tl.addWidget(self.toast_close_btn)
        self.update_toast.move(self.WIN_W - 356, self.WIN_H + 30)
        self.update_toast.hide()

    def _dismiss_update_toast(self):
        self._toast_dismissed_ver = getattr(self, "_last_toast_ver", None) or getattr(self, "_latest_online_version", None) or "dismissed"
        self._animate_update_toast(False)

    def _animate_update_toast(self, show):
        if not hasattr(self, "update_toast") or not self.update_toast:
            return
        if show == self._toast_visible:
            return
        self._toast_visible = show
        tx = self.WIN_W - self.update_toast.width() - 20
        target_y = (self.WIN_H - self.update_toast.height() - 18) if show else (self.WIN_H + 30)
        if show:
            self.update_toast.show()
            self.update_toast.raise_()
        if getattr(self, "no_animation_var", None) and self.no_animation_var.get():
            self.update_toast.move(tx, target_y)
            if not show:
                self.update_toast.hide()
            return
        start_y = self.update_toast.y()
        self._toast_anim_gen = getattr(self, "_toast_anim_gen", 0) + 1
        gen = self._toast_anim_gen
        st = {"step": 1}

        def _step():
            if not self._alive or gen != getattr(self, "_toast_anim_gen", 0):
                return
            c = st["step"]
            if c <= 16:
                p = c / 16.0
                s = p * (2.0 - p)
                self.update_toast.move(tx, int(round(start_y + (target_y - start_y) * s)))
                self.update_toast.raise_()
                st["step"] = c + 1
                QTimer.singleShot(12, _step)
            else:
                self.update_toast.move(tx, target_y)
                if not show:
                    self.update_toast.hide()

        _step()

    def _notify_update_status(self, state, text, version=None):
        btn_s = getattr(self, "settings_check_upd_btn", None)
        if state == "checking":
            if btn_s:
                btn_s.configure(text="ПРОВЕРКА...", state="disabled")
        elif state == "up_to_date":
            self._animate_update_toast(False)
            if btn_s:
                btn_s.configure(text="СВЕЖАЯ ВЕРСИЯ", state="normal", border_color="#2eb82e", text_color=("#15803d", "#2eb82e"))
                QTimer.singleShot(3000, lambda: btn_s.configure(
                    text="ПРОВЕРИТЬ ОБНОВЛЕНИЯ", border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color)
                ) if self._alive and btn_s else None)
        elif state == "error_check":
            if btn_s:
                btn_s.configure(text="СБОЙ ПРОВЕРКИ", state="normal", border_color="#ff4b4b", text_color="#ff4b4b")
                QTimer.singleShot(3000, lambda: btn_s.configure(
                    text="ПРОВЕРИТЬ ОБНОВЛЕНИЯ", border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color)
                ) if self._alive and btn_s else None)
        elif state in ("downloading", "ready", "error_dl", "installing"):
            if version:
                self._last_toast_ver = version
            eff_ver = version or getattr(self, "_last_toast_ver", None) or getattr(self, "_latest_online_version", None)
            if btn_s:
                btn_s.configure(text=f"ДОСТУПНА v{eff_ver}" if eff_ver else "ДОСТУПНО ОБНОВЛЕНИЕ", state="normal", border_color="#f1c40f", text_color=("#b45309", "#f1c40f"))
            if self.disable_updates_var.get():
                return
            if state != "installing" and self._toast_dismissed_ver and (self._toast_dismissed_ver == eff_ver or self._toast_dismissed_ver == "dismissed"):
                return
            self.toast_title_lbl.configure(text=f"Доступна WGo v{eff_ver}" if eff_ver else "Вышло обновление WGo")
            self.toast_sub_lbl.configure(text=text)
            if state == "ready":
                self.toast_action_btn.configure(text="Установить", state="normal")
            elif state == "error_dl":
                self.toast_action_btn.configure(text="Скачать", state="normal")
            elif state == "installing":
                self.toast_action_btn.configure(text="...", state="disabled")
            else:
                self.toast_action_btn.configure(text="Открыть", state="normal")
            self._animate_update_toast(True)

    def _all_service_defs(self, include_hidden=False):
        items = list(self._service_defs)
        for cs in self.config.get("custom_sites", []):
            dom = cs.get("domain", "").strip().lower()
            if not dom:
                continue
            sid = "custom_" + re.sub(r"[^a-z0-9]+", "_", dom).strip("_")
            title = cs.get("title") or dom.split(".")[0].capitalize()
            items.append({
                "id": sid, "title": title, "color": self.temp_accent_color,
                "domain": dom, "url": f"https://{dom}",
                "probe_urls": [f"https://{dom}"],
                "logo_urls": [f"https://www.google.com/s2/favicons?domain={dom}&sz=128"],
                "round_logo": True, "is_custom": True, "domains": [dom]
            })
        if not include_hidden:
            hidden_set = set(self.config.get("hidden_services", []))
            if hidden_set:
                items = [d for d in items if d["id"] not in hidden_set]
        order = self.config.get("services_order", [])
        if order:
            rank = {sid: idx for idx, sid in enumerate(order)}
            items.sort(key=lambda d: (0, rank[d["id"]]) if d["id"] in rank else (1, 0))
        return items

    def _rebuild_services_grid(self):
        prev_status = {}
        for sid, old_tile in getattr(self, "service_tiles", {}).items():
            if sid != "add" and old_tile is not None:
                prev_status[sid] = (old_tile._status_text, old_tile._status_ok, old_tile._status_color)
        self.service_tiles = {}
        disabled_set = set(self.config.get("disabled_services", []))
        all_defs = self._all_service_defs()
        movable = []
        for sdef in all_defs:
            sid = sdef["id"]
            is_en = (self.tg_running if sid == "telegram" else (sid not in disabled_set))
            lp = os.path.join(logo_path, f"{sid}.png")
            tile = ServiceTileWidget(
                self, sid, sdef["title"], brand_color=sdef["color"],
                logo_path=lp if os.path.exists(lp) else None,
                enabled=is_en, invert_in_light=bool(sdef.get("invert_in_light", False)),
                parent=self.services_grid
            )
            if sid in prev_status:
                st_txt, st_ok, st_col = prev_status[sid]
                if st_txt:
                    tile.set_probe_status(st_txt, st_ok, st_col)
            if sid == "telegram":
                tile.setToolTip("Telegram · ЛКМ: вкл/выкл прокси · ПКМ: меню · зажать: перетащить")
            else:
                tile.setToolTip(f"{sdef['title']} · ЛКМ: проверить · ПКМ: меню · зажать: перетащить")
            tile.clicked.connect(lambda s=sid: self._on_service_tile_click(s))
            tile.context_requested.connect(lambda pos, s=sid: self.open_service_actions(s, pos))
            tile.drag_started.connect(self._on_service_drag_started)
            tile.drag_moved.connect(self._on_service_drag_moved)
            tile.drag_ended.connect(self._on_service_drag_ended)
            movable.append(tile)
            self.service_tiles[sid] = tile

        add_tile = ServiceTileWidget(self, "add", "Свои сайты", is_add=True, parent=self.services_grid)
        add_tile.setToolTip("Свои сайты")
        add_tile.clicked.connect(lambda: self.switch_page(2))
        self.service_tiles["add"] = add_tile
        self.services_grid.set_tiles(movable, add_tile)

    def _on_service_tile_click(self, sid):
        if sid == "telegram":
            self.toggle_tg()
            return
        sdef = next((d for d in self._all_service_defs() if d["id"] == sid), None)
        if sdef:
            self.probe_single_service(sdef)

    def _destroy_drag_ghost(self):
        self._ghost_anim_gen = getattr(self, "_ghost_anim_gen", 0) + 1
        if getattr(self, "_drag_ghost", None) is not None:
            self._drag_ghost.hide()
            self._drag_ghost.setParent(None)
            self._drag_ghost.deleteLater()
            self._drag_ghost = None

    def _on_service_drag_started(self, sid, global_pos, offset):
        tile = self.service_tiles.get(sid)
        if not tile:
            return
        self._destroy_drag_ghost()
        self._drag_sid = sid
        self._drag_offset = offset
        self._drag_initial_order = self.services_grid.get_order()

        pix = tile.render_drag_pixmap()
        ghost = QLabel(self.services_card)
        ghost.setPixmap(pix)
        ghost.setFixedSize(pix.size())
        ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        ghost.setStyleSheet("background: transparent;")
        card_pt = self.services_card.mapFromGlobal(global_pos) - offset
        ghost.move(card_pt)
        ghost.show()
        ghost.raise_()
        self._drag_ghost = ghost

        tile.set_placeholder(True)
        self.btn_probe_services.hide()
        self.drop_zone_tune.set_text("Вкл/выкл прокси" if sid == "telegram" else "Быстрый подбор")
        self.drop_zone_tune.set_drag_over(False)
        self.drop_zone_remove.set_drag_over(False)
        self.drop_zone_tune.show()
        self.drop_zone_remove.show()

    def _on_service_drag_moved(self, sid, global_pos):
        if self._drag_sid != sid or self._drag_ghost is None:
            return
        card_pt = self.services_card.mapFromGlobal(global_pos) - self._drag_offset
        self._drag_ghost.move(card_pt)
        self._drag_ghost.raise_()

        over_tune = self.drop_zone_tune.isVisible() and self.drop_zone_tune.rect().contains(self.drop_zone_tune.mapFromGlobal(global_pos))
        over_rem = self.drop_zone_remove.isVisible() and self.drop_zone_remove.rect().contains(self.drop_zone_remove.mapFromGlobal(global_pos))
        self.drop_zone_tune.set_drag_over(over_tune)
        self.drop_zone_remove.set_drag_over(over_rem)

        if not over_tune and not over_rem:
            scroll_pt = self.services_scroll.mapFromGlobal(global_pos)
            if -24 <= scroll_pt.y() <= self.services_scroll.height() + 24:
                grid_pt = self.services_grid.mapFromGlobal(global_pos) - self._drag_offset + QPoint(55, 52)
                self.services_grid.preview_insert(sid, grid_pt)

    def _on_service_drag_ended(self, sid, global_pos):
        if self._drag_sid != sid:
            return
        self._drag_sid = None
        over_tune = self.drop_zone_tune.isVisible() and self.drop_zone_tune.rect().contains(self.drop_zone_tune.mapFromGlobal(global_pos))
        over_rem = self.drop_zone_remove.isVisible() and self.drop_zone_remove.rect().contains(self.drop_zone_remove.mapFromGlobal(global_pos))

        self.drop_zone_tune.set_drag_over(False)
        self.drop_zone_remove.set_drag_over(False)
        self.drop_zone_tune.hide()
        self.drop_zone_remove.hide()
        self.btn_probe_services.show()

        tile = self.service_tiles.get(sid)
        if over_rem:
            self._destroy_drag_ghost()
            self._remove_from_home(sid, animated=True)
            return

        if over_tune:
            if self._drag_initial_order:
                self.services_grid.set_order(self._drag_initial_order, animate=True)
            self._animate_ghost_settle(sid, tile, on_done=lambda s=sid: self._trigger_drop_tune(s))
            return

        new_order = self.services_grid.get_order()
        if new_order != self._drag_initial_order:
            self.config["services_order"] = new_order
            self.save_config()
        self._animate_ghost_settle(sid, tile)

    def _animate_ghost_settle(self, sid, tile, on_done=None):
        ghost = self._drag_ghost
        target_grid_pt = self.services_grid.target_pos_for(sid)
        no_anim = bool(getattr(self, "no_animation_var", None) and self.no_animation_var.get())
        if ghost is None or target_grid_pt is None or no_anim:
            self._destroy_drag_ghost()
            if tile is not None:
                tile.set_placeholder(False)
            if on_done:
                on_done()
            return

        target_global = self.services_grid.mapToGlobal(target_grid_pt)
        target_card = self.services_card.mapFromGlobal(target_global)
        sx, sy = float(ghost.x()), float(ghost.y())
        tx, ty = float(target_card.x()), float(target_card.y())
        self._ghost_anim_gen = getattr(self, "_ghost_anim_gen", 0) + 1
        gen = self._ghost_anim_gen
        st = {"step": 1}
        total = 10

        def _step():
            if not self._alive or gen != getattr(self, "_ghost_anim_gen", 0) or self._drag_ghost is not ghost:
                return
            c = st["step"]
            if c <= total:
                p = c / float(total)
                e = 1.0 - (1.0 - p) * (1.0 - p)
                ghost.move(int(round(sx + (tx - sx) * e)), int(round(sy + (ty - sy) * e)))
                st["step"] = c + 1
                QTimer.singleShot(12, _step)
            else:
                self._destroy_drag_ghost()
                if tile is not None:
                    tile.set_placeholder(False)
                if on_done:
                    on_done()

        _step()

    def _trigger_drop_tune(self, sid):
        if sid == "telegram":
            self.toggle_tg()
            return
        sdef = next((d for d in self._all_service_defs() if d["id"] == sid), None)
        if sdef:
            self.quick_tune_service(sdef)

    def _remove_from_home(self, sid, animated=False):
        sdef = next((d for d in self._all_service_defs(include_hidden=True) if d["id"] == sid), None)
        if not sdef:
            return
        if sdef.get("is_custom"):
            dom = sdef.get("domain", "").lower()
            self.config["custom_sites"] = [
                c for c in self.config.get("custom_sites", []) if c.get("domain", "").lower() != dom
            ]
        else:
            hidden = list(self.config.get("hidden_services", []))
            if sid not in hidden:
                hidden.append(sid)
            self.config["hidden_services"] = hidden
        order = [x for x in self.config.get("services_order", []) if x != sid]
        self.config["services_order"] = order
        self.save_config()
        if animated and sid in self.service_tiles:
            self.service_tiles.pop(sid, None)
            self.services_grid.remove_tile_animated(sid)
        else:
            self._rebuild_services_grid()
        self._refresh_sites_list()
        self.log(f"Убрано с Главной: {sdef['title']}")

    def _normalize_domain(self, raw):
        s = (raw or "").strip().lower()
        if not s:
            return ""
        s = re.sub(r"^https?://", "", s)
        s = s.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        s = s.split(":", 1)[0].strip(".")
        if s.startswith("www."):
            s = s[4:]
        if "." not in s or not re.match(r"^[a-z0-9.-]+$", s):
            return ""
        return s

    def _read_list_domains(self, filename):
        fp = os.path.join(lists_path, filename)
        if not os.path.exists(fp):
            return []
        out = []
        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                for ln in f:
                    st = ln.strip()
                    if st and not st.startswith("#"):
                        out.append(st)
        except Exception:
            pass
        return out

    def _add_domain_to_list(self, filename, domain):
        fp = os.path.join(lists_path, filename)
        os.makedirs(lists_path, exist_ok=True)
        existing = self._read_list_domains(filename)
        if any(d.lower() == domain.lower() for d in existing):
            return False
        try:
            need_nl = False
            if os.path.exists(fp) and os.path.getsize(fp) > 0:
                with open(fp, "rb") as rf:
                    rf.seek(-1, os.SEEK_END)
                    need_nl = rf.read(1) != b"\n"
            with open(fp, "a", encoding="utf-8") as wf:
                if need_nl:
                    wf.write("\n")
                wf.write(domain + "\n")
            return True
        except Exception:
            return False

    def _remove_domain_from_list(self, filename, domain):
        fp = os.path.join(lists_path, filename)
        if not os.path.exists(fp):
            return False
        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.read().splitlines()
            target = domain.strip().lower()
            new_lines = [ln for ln in lines if ln.strip().lower() != target]
            if len(new_lines) == len(lines):
                return False
            with open(fp, "w", encoding="utf-8") as f:
                f.write("\n".join(new_lines) + ("\n" if new_lines else ""))
            return True
        except Exception:
            return False

    def _build_custom_method_page(self, card_color, border_color, hover_color, text_color):
        wrap = QWidget(self.main_stack)
        wrap.setStyleSheet("background: transparent;")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(22, 18, 22, 18)
        wl.setSpacing(12)

        top_hdr = QHBoxLayout()
        top_hdr.setContentsMargins(2, 0, 2, 0)
        top_hdr.setSpacing(10)
        top_hdr.addWidget(ThemedLabel(self, "Свой метод", wrap, font_spec=("Segoe UI", 18, "bold"), text_color=text_color))
        top_hdr.addStretch(1)
        self.cm_segment = SegmentedControl(
            self,
            [("gen", "Генератор"), ("list", "Мои методы")],
            accent_color=self.temp_accent_color, parent=wrap, height=34
        )
        self.cm_segment.setFixedWidth(280)
        self.cm_segment.changed.connect(self._set_cm_subpage)
        top_hdr.addWidget(self.cm_segment)
        wl.addLayout(top_hdr)

        self.cm_stack = SlidingStackedWidget(self, wrap, orientation="horizontal", duration_ms=170, bg_color=("#f2f2f2", "#080808"))
        self.cm_stack.setStyleSheet("background: transparent;")

        p_gen = QWidget(self.cm_stack)
        p_gen.setStyleSheet("background: transparent;")
        pg_lay = QVBoxLayout(p_gen)
        pg_lay.setContentsMargins(0, 0, 0, 0)
        pg_lay.setSpacing(12)

        gen_card = RoundedFrame(self, p_gen, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=18)
        gc_lay = QVBoxLayout(gen_card)
        gc_lay.setContentsMargins(20, 16, 20, 16)
        gc_lay.setSpacing(12)

        gh_row = QHBoxLayout()
        gh_row.setSpacing(10)
        gh_txt = QVBoxLayout()
        gh_txt.setSpacing(2)
        gh_txt.addWidget(ThemedLabel(self, "Подбор под провайдера", gen_card, font_spec=("Segoe UI", 15, "bold"), text_color=text_color))
        self.gen_status_lbl = ThemedLabel(self, "Готов к запуску", gen_card, font_spec=("Segoe UI", 12), text_color=("#52525e", "#9a9aa8"))
        gh_txt.addWidget(self.gen_status_lbl)
        gh_row.addLayout(gh_txt, 1)

        self._gen_mode = "full"
        self.gen_mode_seg = SegmentedControl(
            self,
            [("fast", "Быстрый (~1 мин)"), ("full", "Полный (~2-3 мин)")],
            accent_color=self.temp_accent_color, parent=gen_card, height=32
        )
        self.gen_mode_seg.setFixedWidth(266)
        self.gen_mode_seg.set_current("full", emit=False)
        self.gen_mode_seg.changed.connect(self._set_gen_mode)
        self.gen_mode_seg.setToolTip("Быстрый проверяет меньше вариантов, Полный точнее подбирает под сложный ТСПУ")
        gh_row.addWidget(self.gen_mode_seg)

        self.btn_gen_toggle = StyledButton(
            self, text="Запустить", command=self.toggle_strategy_generator, parent=gen_card,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=34, width=128, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        gh_row.addWidget(self.btn_gen_toggle)
        gc_lay.addLayout(gh_row)

        prog_col = QVBoxLayout()
        prog_col.setSpacing(5)
        self.gen_progress = ThinProgressBar(self, accent_color=self.temp_accent_color, parent=gen_card, height=6)
        prog_col.addWidget(self.gen_progress)
        pm_row = QHBoxLayout()
        pm_row.setContentsMargins(1, 0, 1, 0)
        self.gen_step_lbl = ThemedLabel(self, "3 ветки: YouTube · Discord/CF · Сайты", gen_card, font_spec=("Segoe UI", 12), text_color="#787886")
        pm_row.addWidget(self.gen_step_lbl)
        pm_row.addStretch(1)
        self.gen_timer_lbl = ThemedLabel(self, "00:00", gen_card, font_spec=("Consolas", 12), text_color="#787886")
        pm_row.addWidget(self.gen_timer_lbl)
        prog_col.addLayout(pm_row)
        gc_lay.addLayout(prog_col)

        br_row = QHBoxLayout()
        br_row.setSpacing(10)
        self._gen_branch_cards = {}
        sub_bg = ("#e0e0e8", "#111116")
        sub_br = ("#ccccd6", "#1d1d25")
        for bkey, btitle in [("yt", "YouTube"), ("cf", "Discord и CF"), ("gen", "Остальные")]:
            bc = RoundedFrame(self, gen_card, fg_color=sub_bg, border_color=sub_br, border_width=1, corner_radius=12)
            bc.setFixedHeight(86)
            bl = QVBoxLayout(bc)
            bl.setContentsMargins(12, 9, 12, 9)
            bl.setSpacing(4)
            bh = QHBoxLayout()
            bh.setSpacing(6)
            bh.addWidget(ThemedLabel(self, btitle, bc, font_spec=("Segoe UI", 13, "bold"), text_color=text_color))
            bh.addStretch(1)
            b_sc = ThemedLabel(self, "—", bc, font_spec=("Segoe UI", 13, "bold"), text_color="#787886")
            bh.addWidget(b_sc)
            bl.addLayout(bh)
            b_meta = ThemedLabel(self, "Ожидание", bc, font_spec=("Segoe UI", 12), text_color=("#52525e", "#9a9aa8"))
            bl.addWidget(b_meta)
            b_dna = ThemedLabel(self, "—", bc, font_spec=("Consolas", 11), text_color="#6e6e7c")
            bl.addWidget(b_dna)
            br_row.addWidget(bc, 1)
            self._gen_branch_cards[bkey] = {"score": b_sc, "meta": b_meta, "dna": b_dna}
        gc_lay.addLayout(br_row)

        g_sep = RoundedFrame(self, gen_card, fg_color=("#dadAE2", "#1a1a20"))
        g_sep.setFixedHeight(1)
        gc_lay.addWidget(g_sep)

        self.gen_bottom_stack = QStackedWidget(gen_card)
        self.gen_bottom_stack.setStyleSheet("background: transparent;")

        feed_page = QWidget(self.gen_bottom_stack)
        feed_page.setStyleSheet("background: transparent;")
        fp_lay = QVBoxLayout(feed_page)
        fp_lay.setContentsMargins(0, 0, 0, 0)
        fp_lay.setSpacing(0)
        self.gen_feed_scroll = SmoothScrollArea(self, feed_page, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        self.gen_feed_host = QWidget(self.gen_feed_scroll)
        self.gen_feed_host.setStyleSheet("background: transparent;")
        self.gen_feed_lay = QVBoxLayout(self.gen_feed_host)
        self.gen_feed_lay.setContentsMargins(2, 4, 6, 4)
        self.gen_feed_lay.setSpacing(4)
        self.gen_feed_lay.addWidget(ThemedLabel(
            self,
            "Создает новый метод с нуля под ваш интернет (обычный «Авто-подбор» на Главной только проверяет готовые).",
            self.gen_feed_host, font_spec=("Segoe UI", 13), text_color="#787886", wrap=True, pad_y=6
        ))
        self.gen_feed_lay.addStretch(1)
        self.gen_feed_scroll.setWidget(self.gen_feed_host)
        fp_lay.addWidget(self.gen_feed_scroll, 1)
        self.gen_bottom_stack.addWidget(feed_page)

        res_page = QWidget(self.gen_bottom_stack)
        res_page.setStyleSheet("background: transparent;")
        rp_lay = QVBoxLayout(res_page)
        rp_lay.setContentsMargins(2, 6, 2, 2)
        rp_lay.setSpacing(10)

        rh_row = QHBoxLayout()
        rh_row.setSpacing(10)
        self.gen_res_badge = ThemedLabel(
            self, "100%", res_page, font_spec=("Segoe UI", 14, "bold"),
            fg_color=("#dcfce7", "#102415"), text_color=("#15803d", "#2eb82e"),
            corner_radius=8, pad_x=12, pad_y=4
        )
        rh_row.addWidget(self.gen_res_badge)
        self.gen_res_title = ThemedLabel(self, "Метод подобран", res_page, font_spec=("Segoe UI", 15, "bold"), text_color=text_color)
        rh_row.addWidget(self.gen_res_title, 1)
        self.gen_res_meta = ThemedLabel(self, "", res_page, font_spec=("Segoe UI", 12), text_color=("#52525e", "#9a9aa8"))
        rh_row.addWidget(self.gen_res_meta)
        rp_lay.addLayout(rh_row)

        self.gen_res_note = ThemedLabel(self, "", res_page, font_spec=("Segoe UI", 12), text_color="#8a8a98", wrap=True)
        rp_lay.addWidget(self.gen_res_note)

        rp_lay.addSpacing(6)

        ra_row = QHBoxLayout()
        ra_row.setSpacing(8)
        self.gen_save_name_var = ObservableVar("Автометод")
        self.gen_save_name_entry = StyledEntry(
            self, self.gen_save_name_var, parent=res_page, width=180, height=34, corner_radius=8,
            font_spec=("Segoe UI", 13), fg_color=("#ffffff", "#141419"), border_color=("#d4d4dc", "#22222b")
        )
        self.gen_save_name_entry.setPlaceholderText("Название метода")
        ra_row.addWidget(self.gen_save_name_entry)

        self.btn_gen_save = StyledButton(
            self, text="Сохранить и запустить", command=self._save_generated_method, parent=res_page,
            fg_color="transparent", hover_color=self.hover_green,
            border_width=2, border_color="#2eb82e", text_color="#2eb82e",
            height=34, width=186, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        ra_row.addWidget(self.btn_gen_save)

        self.btn_gen_share = StyledButton(
            self, text="Поделиться", command=self._share_generated_method, parent=res_page,
            fg_color=("#dcdce4", "#1b1b23"), hover_color=("#d0d0dc", "#262632"),
            border_width=0, text_color=("#18181b", "#e4e4ee"),
            height=34, width=110, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        ra_row.addWidget(self.btn_gen_share)

        ra_row.addStretch(1)

        self.btn_gen_reset = StyledButton(
            self, text="Заново", command=self._reset_generator_view, parent=res_page,
            fg_color="transparent", border_width=0,
            text_color="#8a8a98", hover_color=("#dcdce4", "#181820"),
            height=34, width=76, font_spec=("Segoe UI", 12), corner_radius=8
        )
        ra_row.addWidget(self.btn_gen_reset)
        rp_lay.addLayout(ra_row)
        rp_lay.addStretch(1)

        self.gen_bottom_stack.addWidget(res_page)
        gc_lay.addWidget(self.gen_bottom_stack, 1)

        pg_lay.addWidget(gen_card, 1)
        self.cm_stack.addWidget(p_gen)

        p_list = QWidget(self.cm_stack)
        p_list.setStyleSheet("background: transparent;")
        pl_lay = QVBoxLayout(p_list)
        pl_lay.setContentsMargins(0, 0, 0, 0)
        pl_lay.setSpacing(12)

        imp_bar = RoundedFrame(self, p_list, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=12)
        imp_bar.setFixedHeight(46)
        ib_l = QHBoxLayout(imp_bar)
        ib_l.setContentsMargins(8, 5, 6, 5)
        ib_l.setSpacing(6)
        self.cm_import_var = ObservableVar("")
        self.cm_import_entry = StyledEntry(
            self, self.cm_import_var, parent=imp_bar, width=300, height=34, corner_radius=8,
            font_spec=("Segoe UI", 13), fg_color="transparent", border_color="transparent"
        )
        self.cm_import_entry.setFixedWidth(16777215)
        self.cm_import_entry.setPlaceholderText("Вставьте код WGO-... или строку метода")
        self.cm_import_entry.returnPressed.connect(self._import_method_code)
        ib_l.addWidget(self.cm_import_entry, 1)

        self.btn_cm_paste = StyledButton(
            self, text="Из буфера", command=self._paste_and_import_method, parent=imp_bar,
            fg_color="transparent", border_width=0,
            text_color=("#44444e", "#a4a4b4"), hover_color=("#dcdce4", "#181820"),
            height=32, width=92, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        ib_l.addWidget(self.btn_cm_paste)

        self.btn_cm_import = StyledButton(
            self, text="Импорт", command=self._import_method_code, parent=imp_bar,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=32, width=88, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        ib_l.addWidget(self.btn_cm_import)
        pl_lay.addWidget(imp_bar)

        list_card = RoundedFrame(self, p_list, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=18)
        lc_lay = QVBoxLayout(list_card)
        lc_lay.setContentsMargins(18, 14, 18, 14)
        lc_lay.setSpacing(10)

        lh_row = QHBoxLayout()
        lh_row.setContentsMargins(2, 0, 2, 0)
        lh_row.setSpacing(10)
        lh_row.addWidget(ThemedLabel(self, "Сохраненные методы", list_card, font_spec=("Segoe UI", 15, "bold"), text_color=text_color))
        self.cm_status_lbl = ThemedLabel(self, "", list_card, font_spec=("Segoe UI", 12), text_color="#2eb82e")
        lh_row.addWidget(self.cm_status_lbl, 1)
        self.btn_cm_new = StyledButton(
            self, text="+ Вручную", command=lambda: self._open_method_editor(), parent=list_card,
            fg_color=("#dcdce4", "#1b1b23"), hover_color=("#d0d0dc", "#262632"),
            border_width=0, text_color=("#18181b", "#e4e4ee"),
            height=30, width=102, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        lh_row.addWidget(self.btn_cm_new)
        lc_lay.addLayout(lh_row)

        l_sep1 = RoundedFrame(self, list_card, fg_color=("#dadAE2", "#1a1a20"))
        l_sep1.setFixedHeight(1)
        lc_lay.addWidget(l_sep1)

        self.cm_scroll = SmoothScrollArea(self, list_card, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        self.cm_list_host = QWidget(self.cm_scroll)
        self.cm_list_host.setStyleSheet("background: transparent;")
        self.cm_list_lay = QVBoxLayout(self.cm_list_host)
        self.cm_list_lay.setContentsMargins(0, 0, 6, 4)
        self.cm_list_lay.setSpacing(0)
        self.cm_list_lay.addStretch(1)
        self.cm_scroll.setWidget(self.cm_list_host)
        lc_lay.addWidget(self.cm_scroll, 1)

        l_sep2 = RoundedFrame(self, list_card, fg_color=("#dadAE2", "#1a1a20"))
        l_sep2.setFixedHeight(1)
        lc_lay.addWidget(l_sep2)

        lf_row = QHBoxLayout()
        lf_row.setContentsMargins(2, 2, 2, 0)
        lf_row.setSpacing(8)
        lf_row.addWidget(ThemedLabel(self, "methods-custom.txt не затирается при обновлении", list_card, font_spec=("Segoe UI", 12), text_color="#787886"))
        lf_row.addStretch(1)

        self.btn_cm_share_cur = StyledButton(
            self, text="Поделиться текущим", command=self._share_active_method_from_cm, parent=list_card,
            fg_color="transparent", border_width=0,
            text_color=("#44444e", "#a4a4b4"), hover_color=("#dcdce4", "#181820"),
            height=28, width=152, font_spec=("Segoe UI", 12, "bold"), corner_radius=7
        )
        lf_row.addWidget(self.btn_cm_share_cur)

        self.btn_cm_open_file = StyledButton(
            self, text="Открыть файл", command=self._open_custom_methods_file, parent=list_card,
            fg_color="transparent", border_width=0,
            text_color="#787886", hover_color=("#dcdce4", "#181820"),
            height=28, width=106, font_spec=("Segoe UI", 12), corner_radius=7
        )
        lf_row.addWidget(self.btn_cm_open_file)
        lc_lay.addLayout(lf_row)

        pl_lay.addWidget(list_card, 1)
        self.cm_stack.addWidget(p_list)

        wl.addWidget(self.cm_stack, 1)

        self._strategy_gen = None
        self._gen_winner = None
        self._gen_start_ts = 0.0
        self._gen_clock = QTimer(self)
        self._gen_clock.setInterval(1000)
        self._gen_clock.timeout.connect(self._tick_gen_clock)
        self._cm_rows = {}
        return wrap

    def _set_cm_subpage(self, key):
        idx = 0 if key == "gen" else 1
        if idx == 1:
            self._refresh_custom_methods_list()
        self.cm_stack.slide_to(idx)

    def _set_gen_mode(self, key):
        if self._strategy_gen is not None:
            self.gen_mode_seg.set_current(self._gen_mode, emit=False)
            return
        self._gen_mode = key if key in ("fast", "full") else "full"

    def _tick_gen_clock(self):
        if self._strategy_gen is None:
            self._gen_clock.stop()
            return
        sec = max(0, int(time.time() - self._gen_start_ts))
        m, s = divmod(sec, 60)
        self.gen_timer_lbl.configure(text=f"{m:02d}:{s:02d}")

    def _clear_gen_feed(self):
        while self.gen_feed_lay.count():
            it = self.gen_feed_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.gen_feed_lay.addStretch(1)

    def _append_gen_feed(self, text, color="#9a9aa8", bold=False):
        lbl = ThemedLabel(
            self, text, self.gen_feed_host,
            font_spec=("Consolas", 12, "bold") if bold else ("Consolas", 12),
            text_color=color
        )
        self.gen_feed_lay.insertWidget(0, lbl)
        while self.gen_feed_lay.count() > 29:
            it = self.gen_feed_lay.takeAt(self.gen_feed_lay.count() - 2)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _update_gen_branch_cards(self, res, gen_obj):
        if not res:
            return
        mapping = [
            ("yt", "g_dna", f"{res['yt_ping']} ms · {res['yt_kbps']} KB/s" if res["yt_ok"] else "Нет ответа"),
            ("cf", "cf_dna", f"{res['cf_ping']} ms" if res["cf_ok"] else "Нет ответа"),
            ("gen", "gen_dna", f"{res['gen_ping']} ms" if res["gen_ok"] else "Нет ответа")
        ]
        for bkey, dkey, meta_str in mapping:
            ok = res[f"{bkey}_ok"]
            tot = res[f"{bkey}_total"]
            col = "#2eb82e" if (tot > 0 and ok == tot) else ("#f1c40f" if ok > 0 else "#ff4b4b")
            card = self._gen_branch_cards[bkey]
            card["score"].configure(text=f"{ok}/{tot}", text_color=col)
            card["meta"].configure(text=meta_str)
            dna = res.get(dkey)
            if dna is not None and gen_obj is not None:
                card["dna"].configure(text=gen_obj.short_dna_label(dna))

    def _reset_generator_view(self):
        if self._strategy_gen is not None:
            return
        self._gen_winner = None
        self.gen_bottom_stack.setCurrentIndex(0)
        self.gen_progress.set_progress(0.0)
        self.gen_status_lbl.configure(text="Готов к запуску", text_color=("#52525e", "#9a9aa8"))
        self.gen_step_lbl.configure(text="3 ветки: YouTube · Discord/CF · Сайты")
        self.gen_timer_lbl.configure(text="00:00")
        for bkey in ("yt", "cf", "gen"):
            self._gen_branch_cards[bkey]["score"].configure(text="—", text_color="#787886")
            self._gen_branch_cards[bkey]["meta"].configure(text="Ожидание")
            self._gen_branch_cards[bkey]["dna"].configure(text="—")
        self._clear_gen_feed()
        self.gen_feed_lay.insertWidget(0, ThemedLabel(
            self,
            "Создает новый метод с нуля под ваш интернет (обычный «Авто-подбор» на Главной только проверяет готовые).",
            self.gen_feed_host, font_spec=("Segoe UI", 13), text_color="#787886", wrap=True, pad_y=6
        ))

    def toggle_strategy_generator(self):
        if self._strategy_gen is not None:
            self._strategy_gen.stop()
            self.gen_status_lbl.configure(text="Остановка...", text_color="#f1c40f")
            self.btn_gen_toggle.configure(text="Остановка...", state="disabled")
            return

        if self.is_testing or getattr(self, "_winws_busy", False):
            self.gen_status_lbl.configure(text="Дождитесь завершения текущего теста", text_color="#f1c40f")
            return

        from bin.wgo.method_engine import StrategyGenerator

        self._stop_app_tracker()
        self.is_testing = True
        self.winws_running = False
        self._last_ui_states = None
        self.update_ui()

        self._gen_winner = None
        self._gen_start_ts = time.time()
        self.gen_bottom_stack.setCurrentIndex(0)
        self._clear_gen_feed()
        self.gen_progress.set_progress(-1)
        self.gen_timer_lbl.configure(text="00:00")
        self.gen_step_lbl.configure(text="Подготовка...")
        self.gen_status_lbl.configure(text="Запуск генератора...", text_color=self.temp_accent_color)
        for bkey in ("yt", "cf", "gen"):
            self._gen_branch_cards[bkey]["score"].configure(text="...", text_color="#787886")
            self._gen_branch_cards[bkey]["meta"].configure(text="Проверка...")
            self._gen_branch_cards[bkey]["dna"].configure(text="—")
        self.btn_gen_toggle.configure(
            text="Остановить", state="normal",
            fg_color=("#fee2e2", "#261013"), hover_color=("#fecaca", "#38141a"),
            border_width=1, border_color="#ff4b4b", text_color="#ff4b4b"
        )
        self._gen_clock.start()

        gen = StrategyGenerator(
            base_path, bin_path, lists_path,
            mode=self._gen_mode,
            on_event=lambda ev: self.after(0, lambda e=ev: self._on_gen_event(e, gen)),
            stop_winws_fn=self.stop_winws_service,
            manage_hosts_fn=self.manage_hosts
        )
        self._strategy_gen = gen
        self.log(f"Запущен генератор метода ({'Быстрый' if self._gen_mode == 'fast' else 'Полный'})")
        threading.Thread(target=gen.run, daemon=True).start()

    def _restore_gen_button(self):
        self.btn_gen_toggle.configure(
            text="Запустить", state="normal",
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff")
        )

    def _on_gen_event(self, ev, gen_obj):
        if self._strategy_gen is not None and gen_obj is not self._strategy_gen:
            return
        etype = ev.get("type")
        if etype == "status":
            self.gen_status_lbl.configure(text=ev.get("text", ""), text_color=("#33333e", "#c8c8d4"))
        elif etype == "init":
            self.gen_progress.set_progress(0.02)
            self.gen_step_lbl.configure(
                text=f"Доменов: YT {ev['yt_total']} · CF {ev['cf_total']} · Сайты {ev['gen_total']} (DNS {ev['dns_ok']}/{ev['dns_tot']})"
            )
        elif etype == "base":
            r = ev["res"]
            tot_ok = r["yt_ok"] + r["cf_ok"] + r["gen_ok"]
            tot_all = r["yt_total"] + r["cf_total"] + r["gen_total"]
            pct = int(round(tot_ok * 100 / max(1, tot_all)))
            self._update_gen_branch_cards(r, None)
            self._append_gen_feed(
                f"БЕЗ ОБХОДА  {pct:3d}% · YT {r['yt_ok']}/{r['yt_total']} · CF {r['cf_ok']}/{r['cf_total']} · Сайты {r['gen_ok']}/{r['gen_total']}",
                color="#8a8a98"
            )
        elif etype == "step":
            step = ev["step"]
            total = max(step, max(1, ev["total"]))
            self.gen_progress.set_progress(min(0.98, step / float(total)))
            self.gen_step_lbl.configure(text=f"Шаг {step}/{total} · {ev['stage']}")
            r = ev["res"]
            best = ev.get("best") or r
            self._update_gen_branch_cards(best, gen_obj)
            tot_ok = r["yt_ok"] + r["cf_ok"] + r["gen_ok"]
            tot_all = r["yt_total"] + r["cf_total"] + r["gen_total"]
            pct = int(round(tot_ok * 100 / max(1, tot_all)))
            tag = " ★" if ev.get("is_record") else ""
            col = "#2eb82e" if (ev.get("is_record") or pct == 100) else ("#d4d4e0" if pct >= 80 else "#787886")
            self._append_gen_feed(
                f"[{step:02d}] {ev['stage']:<9} {pct:3d}% · YT {r['yt_ok']}/{r['yt_total']} ({r['yt_kbps']} KB/s) · CF {r['cf_ok']}/{r['cf_total']} · Сайты {r['gen_ok']}/{r['gen_total']}{tag}",
                color=col, bold=bool(ev.get("is_record"))
            )
        elif etype == "error":
            self._strategy_gen = None
            self._gen_clock.stop()
            self.is_testing = False
            self._last_ui_states = None
            self.update_ui()
            self._restore_gen_button()
            self.gen_progress.set_progress(0.0)
            self.gen_step_lbl.configure(text="Завершено с ошибкой")
            self.gen_status_lbl.configure(text=f"Ошибка: {ev.get('message', '')}", text_color="#ff4b4b")
            self.log(f"Ошибка генератора: {ev.get('message', '')}", tag="error")
        elif etype == "done":
            self._strategy_gen = None
            self._gen_clock.stop()
            self.is_testing = False
            self.winws_running = False
            self.force_proc_scan = True
            self._last_ui_states = None
            self.update_ui()
            self._restore_gen_button()

            elapsed = ev.get("elapsed", 0)
            steps_done = ev.get("steps_done", 0)
            m, s = divmod(elapsed, 60)
            self.gen_timer_lbl.configure(text=f"{m:02d}:{s:02d}")
            winner = ev.get("winner")
            base = ev.get("base")

            if not winner:
                self.gen_progress.set_progress(0.0)
                self.gen_step_lbl.configure(text="Остановлено")
                self.gen_status_lbl.configure(text="Остановлено", text_color="#8a8a98")
                return

            from bin.wgo.method_engine import make_unique_method_name
            self._gen_winner = winner
            self._update_gen_branch_cards(winner, gen_obj)
            self.gen_progress.set_progress(1.0)
            if ev.get("cancelled"):
                self.gen_step_lbl.configure(text=f"Прервано · проверено {steps_done} вариантов" if steps_done else "Прервано")
            else:
                self.gen_step_lbl.configure(text=f"Завершено · проверено {steps_done} вариантов" if steps_done else "Завершено")

            tot_after = winner["yt_ok"] + winner["cf_ok"] + winner["gen_ok"]
            tot_all = max(1, winner["yt_total"] + winner["cf_total"] + winner["gen_total"])
            pct = int(round(tot_after * 100 / tot_all))
            tot_before = (base["yt_ok"] + base["cf_ok"] + base["gen_ok"]) if base else 0

            if pct == 100:
                b_fg, b_tc = ("#dcfce7", "#102415"), ("#15803d", "#2eb82e")
            elif pct >= 75:
                b_fg, b_tc = ("#fef3c7", "#261c0c"), ("#b45309", "#f59e0b")
            else:
                b_fg, b_tc = ("#fee2e2", "#261013"), ("#dc2626", "#ff4b4b")

            self.gen_res_badge.configure(text=f"{pct}%", fg_color=b_fg, text_color=b_tc)
            title_txt = f"Подобран: {tot_after}/{tot_all}" + (" (прервано)" if ev.get("cancelled") else "")
            self.gen_res_title.configure(text=title_txt)
            tspu_pct = ev.get("tspu_pct", 0)
            tspu_txt = f" · ТСПУ {tspu_pct}% ({ev.get('tspu_verdict', '')})" if not ev.get("cancelled") else ""
            self.gen_res_meta.configure(text=f"Было {tot_before}/{tot_all}{tspu_txt} · {m:02d}:{s:02d}")

            hard_fails = winner["yt_fails"] + winner["cf_fails"] + winner["gen_fails"]
            flaky_fails = winner.get("yt_flaky", []) + winner.get("cf_flaky", []) + winner.get("gen_flaky", [])
            if hard_fails:
                f_txt = ", ".join(hard_fails[:3]) + (f" (+{len(hard_fails) - 3})" if len(hard_fails) > 3 else "")
                fl_txt = f" · нестабильно: {', '.join(flaky_fails[:2])}" if flaky_fails else ""
                if tspu_pct >= 80:
                    note_txt = f"Жесткий ТСПУ, это близко к максимуму. Не открылись: {f_txt}{fl_txt}."
                elif len(hard_fails) <= 2 and pct >= 90:
                    note_txt = f"Почти все открылось. Не ответили: {f_txt}{fl_txt}."
                else:
                    note_txt = f"Не открылись: {f_txt}{fl_txt}."
                self.gen_res_note.configure(text=note_txt, text_color="#f1c40f")
            elif flaky_fails:
                fl_txt = ", ".join(flaky_fails[:3]) + (f" (+{len(flaky_fails) - 3})" if len(flaky_fails) > 3 else "")
                self.gen_res_note.configure(
                    text=f"Все сайты открылись, но в стресс-тесте были редкие сбои: {fl_txt}.",
                    text_color="#9a9aa8"
                )
            else:
                self.gen_res_note.configure(
                    text="Стресс-тест пройден без сбоев. Сохраните метод или отправьте код другу.",
                    text_color="#8a8a98"
                )

            default_name = make_unique_method_name("Автометод", self.methods)
            self.gen_save_name_var.set(default_name)
            self.gen_status_lbl.configure(
                text=f"Готово · {tot_after}/{tot_all} ({pct}%)" if not ev.get("cancelled") else f"Остановлено · лучший {tot_after}/{tot_all}",
                text_color="#2eb82e" if pct >= 85 else "#f1c40f"
            )
            self.gen_bottom_stack.setCurrentIndex(1)
            self.log(f"Генератор завершил работу: {tot_after}/{tot_all} ({pct}%) за {m:02d}:{s:02d}")

    def _save_generated_method(self):
        if not self._gen_winner or not self._gen_winner.get("cmd"):
            return
        from bin.wgo.method_engine import sanitize_method_name, make_unique_method_name, save_methods_file
        name = sanitize_method_name(self.gen_save_name_var.get(), fallback="Автометод")
        if name in self.builtin_methods:
            name = make_unique_method_name(name, self.methods)
        self.custom_methods[name] = self._gen_winner["cmd"]
        save_methods_file(custom_methods_file, self.custom_methods)
        self.refresh_methods_ui()
        self.method_var.set(name)
        self.save_config()
        self._refresh_custom_methods_list()
        self.log(f"Сохранен свой метод «{name}» в methods-custom.txt")
        self.btn_gen_save.configure(text="Сохранено!")
        QTimer.singleShot(1400, lambda: self.btn_gen_save.configure(text="Сохранить и запустить") if self._alive else None)
        self.toggle_winws(force_start=True)

    def _share_generated_method(self):
        if not self._gen_winner or not self._gen_winner.get("cmd"):
            return
        from bin.wgo.method_engine import encode_method_code, sanitize_method_name
        name = sanitize_method_name(self.gen_save_name_var.get(), fallback="Автометод")
        code = encode_method_code(name, self._gen_winner["cmd"])
        QApplication.clipboard().setText(code)
        self.log(f"Код метода «{name}» скопирован ({len(code)} симв.)")
        self.btn_gen_share.configure(text="Скопирован!")
        QTimer.singleShot(1400, lambda: self.btn_gen_share.configure(text="Поделиться") if self._alive else None)

    def _flash_cm_status(self, text, color="#2eb82e"):
        if not hasattr(self, "cm_status_lbl"):
            return
        self.cm_status_lbl.configure(text=text, text_color=color)
        self._cm_st_gen = getattr(self, "_cm_st_gen", 0) + 1
        g = self._cm_st_gen
        QTimer.singleShot(3000, lambda: self.cm_status_lbl.configure(text="") if (self._alive and getattr(self, "_cm_st_gen", 0) == g) else None)

    def _refresh_custom_methods_list(self):
        if not hasattr(self, "cm_list_lay"):
            return
        from bin.wgo.method_engine import summarize_method_args
        while self.cm_list_lay.count():
            it = self.cm_list_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._cm_rows = {}
        cur_active = self.method_var.get()
        if not self.custom_methods:
            self.cm_list_lay.addWidget(ThemedLabel(
                self,
                "Своих методов пока нет. Создайте в генераторе или вставьте код друга.",
                self.cm_list_host, font_spec=("Segoe UI", 13), text_color="#787886", pad_x=6, pad_y=20
            ))
            self.cm_list_lay.addStretch(1)
            return
        for name, args in self.custom_methods.items():
            row = CustomMethodRow(
                self, name, summary=summarize_method_args(args),
                active=(name == cur_active), parent=self.cm_list_host
            )
            row.activate_clicked.connect(lambda n=name: self._activate_custom_method(n))
            row.share_clicked.connect(lambda n=name, r=row: self._share_method_by_name(n, r))
            row.edit_clicked.connect(lambda n=name: self._open_method_editor(edit_name=n))
            row.delete_clicked.connect(lambda n=name: self._delete_custom_method(n))
            self.cm_list_lay.addWidget(row)
            self._cm_rows[name] = row
        self.cm_list_lay.addStretch(1)

    def _paste_and_import_method(self):
        clip = (QApplication.clipboard().text() or "").strip()
        if not clip:
            self._flash_cm_status("Буфер обмена пуст", "#f1c40f")
            return
        self.cm_import_var.set(clip)
        self._import_method_code()

    def _import_method_code(self):
        raw = self.cm_import_var.get().strip()
        if not raw:
            self._flash_cm_status("Вставьте код WGO-...", "#f1c40f")
            return
        from bin.wgo.method_engine import decode_method_code, make_unique_method_name, save_methods_file
        try:
            name, args = decode_method_code(raw)
        except Exception as e:
            self._flash_cm_status(str(e), "#ff4b4b")
            return
        final_name = make_unique_method_name(name, self.methods)
        self.custom_methods[final_name] = args
        save_methods_file(custom_methods_file, self.custom_methods)
        self.cm_import_var.set("")
        self.refresh_methods_ui()
        self._refresh_custom_methods_list()
        self._flash_cm_status(f"Добавлен: {final_name}", "#2eb82e")
        self.log(f"Импортирован метод «{final_name}»")

    def _activate_custom_method(self, name):
        if name not in self.methods:
            return
        self.method_var.set(name)
        self.save_config()
        for k, row in self._cm_rows.items():
            row.set_active(k == name)
        self.log(f"Выбран свой метод: {name}")
        self.toggle_winws(force_start=True)

    def _share_method_by_name(self, name, row=None):
        args = self.methods.get(name, "")
        if not args:
            return
        from bin.wgo.method_engine import encode_method_code
        code = encode_method_code(name, args)
        QApplication.clipboard().setText(code)
        if row is not None:
            row.flash_copied()
        self._flash_cm_status(f"Код скопирован ({len(code)} симв.)", "#2eb82e")
        self.log(f"Код метода «{name}» скопирован ({len(code)} симв.)")

    def _share_active_method_from_cm(self):
        m_name = self.method_var.get()
        m_args = self.methods.get(m_name, "")
        if not m_args:
            self._flash_cm_status("Нет активного метода", "#ff4b4b")
            return
        from bin.wgo.method_engine import encode_method_code
        code = encode_method_code(m_name, m_args)
        QApplication.clipboard().setText(code)
        self._flash_cm_status(f"«{m_name}» скопирован ({len(code)} симв.)", "#2eb82e")
        self.btn_cm_share_cur.configure(text="Скопирован!")
        QTimer.singleShot(1400, lambda: self.btn_cm_share_cur.configure(text="Поделиться текущим") if self._alive else None)

    def _delete_custom_method(self, name):
        if name not in self.custom_methods:
            return
        from bin.wgo.method_engine import save_methods_file
        self.custom_methods.pop(name, None)
        save_methods_file(custom_methods_file, self.custom_methods)
        self.refresh_methods_ui()
        self._refresh_custom_methods_list()
        self._flash_cm_status(f"Удален: {name}", "#8a8a98")
        self.log(f"Удален свой метод: {name}")

    def _open_custom_methods_file(self):
        os.makedirs(lists_path, exist_ok=True)
        if not os.path.exists(custom_methods_file):
            with open(custom_methods_file, "w", encoding="utf-8") as f:
                pass
        try:
            os.startfile(custom_methods_file)
        except Exception as e:
            self.log(f"Ошибка открытия methods-custom.txt: {e}", tag="error")

    def _open_method_editor(self, edit_name=None):
        from bin.wgo.method_engine import sanitize_method_name, validate_winws_args, save_methods_file
        is_dark = self.is_dark()
        dlg = QDialog(self)
        dlg.setWindowTitle("Редактор метода" if edit_name else "Новый метод")
        dlg.setFixedSize(560, 320)
        dlg.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowCloseButtonHint | Qt.WindowType.WindowTitleHint)
        if os.path.exists(icon_path):
            dlg.setWindowIcon(QIcon(icon_path))
        dlg.setStyleSheet(f"QDialog {{ background-color: {'#0c0c0e' if is_dark else '#f2f2f4'}; }}")
        apply_dwm_titlebar_theme(dlg, is_dark)

        root_l = QVBoxLayout(dlg)
        root_l.setContentsMargins(20, 18, 20, 18)
        root_l.setSpacing(10)

        root_l.addWidget(ThemedLabel(self, "Название", dlg, font_spec=("Segoe UI", 12, "bold"), text_color="#8a8a98"))
        name_var = ObservableVar(edit_name or "")
        name_entry = StyledEntry(
            self, name_var, parent=dlg, width=520, height=36, corner_radius=8,
            font_spec=("Segoe UI", 13), fg_color=("#ffffff", "#141419"), border_color=("#d4d4dc", "#22222b")
        )
        name_entry.setFixedWidth(16777215)
        name_entry.setPlaceholderText("Например: Мой YouTube")
        root_l.addWidget(name_entry)

        root_l.addWidget(ThemedLabel(self, "Параметры winws.exe", dlg, font_spec=("Segoe UI", 12, "bold"), text_color="#8a8a98"))
        args_edit = QTextEdit(dlg)
        args_edit.setFont(make_font("Consolas", 12))
        args_edit.setPlaceholderText("--wf-tcp=80,443 ... --dpi-desync=...")
        if edit_name and edit_name in self.custom_methods:
            args_edit.setPlainText(self.custom_methods[edit_name])
        args_edit.setStyleSheet(
            f"QTextEdit {{ background-color: {'#141419' if is_dark else '#ffffff'}; "
            f"color: {'#ececf2' if is_dark else '#111111'}; "
            f"border: 1px solid {'#22222b' if is_dark else '#d4d4dc'}; border-radius: 8px; padding: 8px; }}"
        )
        root_l.addWidget(args_edit, 1)

        err_lbl = ThemedLabel(self, "", dlg, font_spec=("Segoe UI", 12), text_color="#ff4b4b")
        root_l.addWidget(err_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        if not edit_name:
            def _fill_current():
                cur = self.method_var.get()
                if cur in self.methods:
                    if not name_var.get().strip():
                        name_var.set(f"{cur} (копия)")
                    args_edit.setPlainText(self.methods[cur])
            btn_fill = StyledButton(
                self, text="Взять текущий", command=_fill_current, parent=dlg,
                fg_color="transparent", border_width=0,
                text_color=("#44444e", "#a4a4b4"), hover_color=("#dcdce4", "#181820"),
                height=34, width=124, font_spec=("Segoe UI", 12), corner_radius=8
            )
            btn_row.addWidget(btn_fill)
        btn_row.addStretch(1)

        btn_cancel = StyledButton(
            self, text="Отмена", command=dlg.reject, parent=dlg,
            fg_color="transparent", border_width=0,
            text_color="#8a8a98", hover_color=("#dcdce4", "#181820"),
            height=34, width=84, font_spec=("Segoe UI", 12), corner_radius=8
        )
        btn_row.addWidget(btn_cancel)

        def _save():
            new_name = sanitize_method_name(name_var.get(), fallback="")
            if not new_name:
                err_lbl.configure(text="Укажите название метода")
                return
            if new_name in self.builtin_methods:
                err_lbl.configure(text="Имя занято системным методом")
                return
            clean_args = validate_winws_args(args_edit.toPlainText())
            if not clean_args:
                err_lbl.configure(text="Некорректные параметры winws.exe")
                return
            if edit_name and edit_name != new_name:
                reordered = {}
                for k, v in self.custom_methods.items():
                    if k == edit_name:
                        reordered[new_name] = clean_args
                    else:
                        reordered[k] = v
                self.custom_methods = reordered
            else:
                self.custom_methods[new_name] = clean_args
            save_methods_file(custom_methods_file, self.custom_methods)
            self.refresh_methods_ui()
            if edit_name and self.method_var.get() == edit_name:
                self.method_var.set(new_name)
                self.save_config()
            self._refresh_custom_methods_list()
            self._flash_cm_status(f"Сохранен: {new_name}", "#2eb82e")
            dlg.accept()

        btn_save = StyledButton(
            self, text="Сохранить", command=_save, parent=dlg,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=34, width=108, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        btn_row.addWidget(btn_save)
        root_l.addLayout(btn_row)
        dlg.exec()

    def _build_sites_page(self, card_color, border_color, hover_color, text_color):
        wrap = QWidget(self.main_stack)
        wrap.setStyleSheet("background: transparent;")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(22, 18, 22, 18)
        wl.setSpacing(12)

        top_hdr = QHBoxLayout()
        top_hdr.setContentsMargins(2, 0, 2, 0)
        top_hdr.setSpacing(10)
        top_hdr.addWidget(ThemedLabel(self, "Сайты и списки", wrap, font_spec=("Segoe UI", 18, "bold"), text_color=text_color))
        top_hdr.addStretch(1)
        self.sites_status_lbl = ThemedLabel(self, "", wrap, font_spec=("Segoe UI", 12), text_color="#666670")
        top_hdr.addWidget(self.sites_status_lbl)
        self._sites_last_added_dom = ""
        self.btn_site_fix_now = StyledButton(
            self, text="Подобрать метод", command=self._sites_tune_last_domain, parent=wrap,
            fg_color=("#dcdce4", "#1b1b23"), hover_color=("#d0d0dc", "#262632"),
            border_width=1, border_color=("#c4c4d2", "#2c2c38"),
            text_color=("#18181b", "#e4e4ee"), height=28, width=134,
            font_spec=("Segoe UI", 12, "bold"), corner_radius=7
        )
        self.btn_site_fix_now.hide()
        top_hdr.addWidget(self.btn_site_fix_now)
        wl.addLayout(top_hdr)

        input_bar = RoundedFrame(self, wrap, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=12)
        input_bar.setFixedHeight(44)
        in_row = QHBoxLayout(input_bar)
        in_row.setContentsMargins(6, 5, 6, 5)
        in_row.setSpacing(6)
        self.site_input_var = ObservableVar("")
        self.site_input_entry = StyledEntry(
            self, self.site_input_var, parent=input_bar, width=300, height=32, corner_radius=8,
            font_spec=("Segoe UI", 13), fg_color="transparent", border_color="transparent"
        )
        self.site_input_entry.setFixedWidth(16777215)
        self.site_input_entry.setMinimumWidth(200)
        self.site_input_entry.setPlaceholderText("Вставьте домен или ссылку (например, rutracker.org)")
        self.site_input_entry.returnPressed.connect(self._on_add_site_primary)
        in_row.addWidget(self.site_input_entry, 1)

        self.btn_site_pin = StyledButton(
            self, text="+ На Главную", command=lambda: self._on_add_site("pin"), parent=input_bar,
            fg_color=("#e8e8f0", "#16161d"), border_width=1, border_color=("#d0d0dc", "#252530"),
            text_color=("#33333e", "#c4c4d4"), hover_color=("#dcdce6", "#22222c"),
            height=32, width=116, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        self.btn_site_pin.setToolTip("Добавить в обход и закрепить плиткой на Главной")
        in_row.addWidget(self.btn_site_pin)

        self.btn_site_primary = StyledButton(
            self, text="Добавить", command=self._on_add_site_primary, parent=input_bar,
            fg_color=("#e4e4ec", "#22222a"), hover_color=("#d8d8e4", "#2e2e39"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=32, width=104, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        in_row.addWidget(self.btn_site_primary)
        wl.addWidget(input_bar)

        list_card = RoundedFrame(self, wrap, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=18)
        ll = QVBoxLayout(list_card)
        ll.setContentsMargins(16, 14, 16, 14)
        ll.setSpacing(10)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(6)
        self._sites_mode = "general"
        self.sites_segment = SegmentedControl(
            self,
            [("general", "В обходе"), ("exclude", "Исключения"), ("pinned", "На Главной")],
            accent_color=self.temp_accent_color, parent=list_card, height=34
        )
        self.sites_segment.setFixedWidth(410)
        self.sites_segment.changed.connect(self._set_sites_mode)
        ctrl_row.addWidget(self.sites_segment)

        ctrl_row.addStretch(1)
        self.sites_search_var = ObservableVar("")
        self.sites_search_entry = StyledEntry(
            self, self.sites_search_var, parent=list_card, width=200, height=34, corner_radius=10,
            font_spec=("Segoe UI", 12), fg_color=("#f0f0f5", "#0b0b0e"), border_color=("#d4d4dc", "#1e1e24")
        )
        self.sites_search_entry.setPlaceholderText("Поиск домена...")
        self.sites_search_var.trace_add("write", self._on_sites_search_changed)
        ctrl_row.addWidget(self.sites_search_entry)

        self.btn_sites_clear_search = StyledButton(
            self, text="×", command=lambda: self.sites_search_var.set(""), parent=list_card,
            fg_color=("#e4e4ec", "#1a1a22"), border_width=0,
            text_color="#8a8a98", hover_color=("#d8d8e4", "#262632"),
            height=34, width=30, font_spec=("Segoe UI", 15, "bold"), corner_radius=8
        )
        self.btn_sites_clear_search.setToolTip("Очистить поиск")
        self.btn_sites_clear_search.hide()
        ctrl_row.addWidget(self.btn_sites_clear_search)
        ll.addLayout(ctrl_row)

        self.sites_scroll = SmoothScrollArea(self, list_card, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        self.sites_list_host = QWidget(self.sites_scroll)
        self.sites_list_host.setStyleSheet("background: transparent;")
        self.sites_list_lay = QVBoxLayout(self.sites_list_host)
        self.sites_list_lay.setContentsMargins(0, 0, 6, 4)
        self.sites_list_lay.setSpacing(0)
        self.sites_scroll.setWidget(self.sites_list_host)
        self.sites_scroll.verticalScrollBar().valueChanged.connect(self._on_sites_scroll)
        ll.addWidget(self.sites_scroll, 1)

        foot_sep = RoundedFrame(self, list_card, fg_color=("#e4e4ea", "#1a1a20"))
        foot_sep.setFixedHeight(1)
        ll.addWidget(foot_sep)

        foot_row = QHBoxLayout()
        foot_row.setContentsMargins(2, 2, 2, 0)
        foot_row.setSpacing(8)
        self.sites_count_lbl = ThemedLabel(self, "", list_card, font_spec=("Segoe UI", 12), text_color="#666670")
        foot_row.addWidget(self.sites_count_lbl)
        foot_row.addStretch(1)

        self.btn_cloud_lists = StyledButton(
            self, text="Обновить списки", command=self.update_lists_from_github, parent=list_card,
            fg_color="transparent", border_width=0,
            text_color=("#44444e", "#a4a4b2"), hover_color=("#ececf2", "#1a1a22"),
            height=28, width=130, font_spec=("Segoe UI", 12, "bold"), corner_radius=7
        )
        self.btn_cloud_lists.setToolTip("Подтянуть свежие списки доменов с GitHub")
        foot_row.addWidget(self.btn_cloud_lists)

        self.btn_open_lists_dir = StyledButton(
            self, text="Открыть папку", command=lambda: os.startfile(lists_path), parent=list_card,
            fg_color="transparent", border_width=0,
            text_color=("#666672", "#787886"), hover_color=("#ececf2", "#1a1a22"),
            height=28, width=112, font_spec=("Segoe UI", 12), corner_radius=7
        )
        foot_row.addWidget(self.btn_open_lists_dir)
        ll.addLayout(foot_row)
        wl.addWidget(list_card, 1)

        self._sites_filtered_data = []
        self._sites_rendered_count = 0
        self._sites_pinned_set = set()
        self._sites_loaded = False
        return wrap

    def _on_add_site_primary(self):
        if self._sites_mode == "exclude":
            self._on_add_site("exclude")
        elif self._sites_mode == "pinned":
            self._on_add_site("pin")
        else:
            self._on_add_site("bypass")

    def _set_sites_mode(self, mode):
        self._sites_mode = mode
        if hasattr(self, "sites_segment") and self.sites_segment:
            self.sites_segment.set_current(mode, emit=False)
        if hasattr(self, "btn_site_primary") and self.btn_site_primary:
            if mode == "exclude":
                self.btn_site_primary.configure(text="Исключить")
                self.btn_site_pin.show()
            elif mode == "pinned":
                self.btn_site_primary.configure(text="Закрепить")
                self.btn_site_pin.hide()
            else:
                self.btn_site_primary.configure(text="Добавить")
                self.btn_site_pin.show()
        self._refresh_sites_list()

    def _on_add_site(self, action):
        raw = self.site_input_var.get()
        dom = self._normalize_domain(raw)
        if not dom:
            self.sites_status_lbl.configure(text="Некорректный домен (пример: chatgpt.com)", text_color="#ff4b4b")
            return
        changed = False
        if action == "exclude":
            added = self._add_domain_to_list("list-exclude.txt", dom)
            self.sites_status_lbl.configure(
                text=f"Добавлено в исключения: {dom}" if added else f"Уже в исключениях: {dom}",
                text_color="#2eb82e" if added else "#f1c40f"
            )
            if added:
                self.log(f"Домен добавлен в исключения: {dom}")
                changed = True
            self._set_sites_mode("exclude")
        else:
            added = self._add_domain_to_list("list-general.txt", dom)
            if added:
                self.log(f"Домен добавлен в обход: {dom}")
                changed = True
            if action == "pin":
                cur_custom = list(self.config.get("custom_sites", []))
                hidden_list = list(self.config.get("hidden_services", []))
                matched_builtin = next(
                    (d for d in self._service_defs if dom == d.get("domain", "").lower() or dom in [x.lower() for x in d.get("domains", [])]),
                    None
                )
                if matched_builtin and matched_builtin["id"] in hidden_list:
                    hidden_list.remove(matched_builtin["id"])
                    self.config["hidden_services"] = hidden_list
                    self.save_config()
                    self._rebuild_services_grid()
                    self._ensure_service_logos_async()
                    self.sites_status_lbl.configure(text=f"Возвращено на Главную: {matched_builtin['title']}", text_color="#2eb82e")
                    self.log(f"Сервис возвращен на Главную: {matched_builtin['title']}")
                elif (matched_builtin and matched_builtin["id"] not in hidden_list) or any(c.get("domain", "").lower() == dom for c in cur_custom):
                    self.sites_status_lbl.configure(text=f"Уже на Главной: {dom}", text_color="#f1c40f")
                else:
                    title = dom.split(".")[0].capitalize()
                    cur_custom.append({"domain": dom, "title": title})
                    self.config["custom_sites"] = cur_custom
                    self.save_config()
                    self._rebuild_services_grid()
                    self._ensure_service_logos_async()
                    self.sites_status_lbl.configure(text=f"Закреплено на Главной: {dom}", text_color="#2eb82e")
                    self.log(f"Сайт закреплен на Главной: {dom}")
                self._set_sites_mode("pinned")
            else:
                self.sites_status_lbl.configure(
                    text=f"Добавлено в обход: {dom}" if added else f"Уже в обходе: {dom}",
                    text_color="#2eb82e" if added else "#f1c40f"
                )
                self._set_sites_mode("general")

        self.site_input_var.set("")
        if hasattr(self, "btn_site_fix_now"):
            self.btn_site_fix_now.hide()
        if changed and self.winws_running:
            self.toggle_winws(force_start=True)
            if action != "exclude":
                self._sites_last_added_dom = dom
                self.sites_status_lbl.configure(text=f"Применяем для {dom}...", text_color="#f1c40f")
                self._probe_added_site_async(dom)
        elif action != "exclude" and not self.winws_running:
            self.sites_status_lbl.configure(text=f"Добавлено: {dom} (включите Обход DPI на Главной)", text_color="#f1c40f")

    def _on_sites_search_changed(self, *args):
        q = (self.sites_search_var.get() or "").strip()
        if hasattr(self, "btn_sites_clear_search"):
            self.btn_sites_clear_search.setVisible(bool(q))
        self._refresh_sites_list()

    def _probe_added_site_async(self, dom):
        def _w():
            import requests
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            time.sleep(1.3)
            if not self._alive:
                return
            t0 = time.perf_counter()
            ok = False
            ms = 0
            try:
                with requests.Session() as s:
                    r = s.get(
                        f"https://{dom}",
                        headers={"User-Agent": "Mozilla/5.0", "Connection": "close"},
                        timeout=(2.5, 3.0), verify=False, stream=True
                    )
                    for ch in r.iter_content(chunk_size=4096):
                        if ch:
                            break
                    r.close()
                    ok = True
                    ms = int((time.perf_counter() - t0) * 1000)
            except Exception:
                ok = False

            def _ui():
                if ok:
                    self.sites_status_lbl.configure(text=f"Готово: {dom} открывается ({ms} ms)", text_color="#2eb82e")
                    self.btn_site_fix_now.hide()
                else:
                    self.sites_status_lbl.configure(text=f"{dom} еще не отвечает", text_color="#f1c40f")
                    self.btn_site_fix_now.show()

            self.after(0, _ui)

        threading.Thread(target=_w, daemon=True).start()

    def _sites_tune_last_domain(self):
        dom = getattr(self, "_sites_last_added_dom", "")
        if not dom:
            return
        self.switch_page(3)
        if hasattr(self, "diag_segment") and self.diag_segment:
            self.diag_segment.set_current("site", emit=False)
        self._switch_diag_tab("site")
        self.diag_site_var.set(dom)
        self._last_analyzed_host = dom
        self._diag_tune_analyzed_site()

    def _unpin_custom_site(self, domain):
        cur_custom = [c for c in self.config.get("custom_sites", []) if c.get("domain", "").lower() != domain.lower()]
        self.config["custom_sites"] = cur_custom
        self.save_config()
        self._rebuild_services_grid()
        self._refresh_sites_list()
        self.log(f"Сайт убран с Главной: {domain}")

    def _refresh_sites_list(self):
        if not hasattr(self, "sites_list_lay"):
            return
        while self.sites_list_lay.count():
            it = self.sites_list_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        gen_items = self._read_list_domains("list-general.txt")
        google_items = self._read_list_domains("list-google.txt")
        cf_items = self._read_list_domains("list-cf.txt")
        excl_items = self._read_list_domains("list-exclude.txt")
        all_home = self._all_service_defs()
        self._sites_pinned_set = {d.get("domain", "").lower() for d in all_home if d.get("domain")}

        bypass_merged = []
        seen_b = set()
        for src_fn, tag, lst in (
            ("list-general.txt", "", gen_items),
            ("list-google.txt", "Google / YouTube", google_items),
            ("list-cf.txt", "Discord / CF", cf_items),
        ):
            for raw_d in lst:
                clean_d = raw_d.lstrip("^").strip()
                k_low = clean_d.lower()
                if not k_low or k_low in seen_b:
                    continue
                seen_b.add(k_low)
                is_tech = raw_d.startswith("^") or k_low.startswith(("dns.", "doh."))
                bypass_merged.append((is_tech, clean_d, tag, src_fn, raw_d))
        bypass_merged.sort(key=lambda x: (1 if x[0] else 0))

        if hasattr(self, "sites_segment") and self.sites_segment:
            self.sites_segment.set_items([
                ("general", f"В обходе ({len(bypass_merged)})"),
                ("exclude", f"Исключения ({len(excl_items)})"),
                ("pinned", f"На Главной ({len(all_home)})")
            ])

        query = (self.sites_search_var.get() or "").strip().lower()
        mode = self._sites_mode
        if mode == "general":
            raw_data = [
                (clean_d, tag, True, clean_d.lower() in self._sites_pinned_set, True, (src_fn, raw_d))
                for _, clean_d, tag, src_fn, raw_d in bypass_merged
            ]
        elif mode == "exclude":
            raw_data = [(d.lstrip("^"), "", False, False, True, ("list-exclude.txt", d)) for d in excl_items]
        else:
            raw_data = []
            for sdef in all_home:
                dom = sdef.get("domain") or sdef.get("title", "")
                is_cust = bool(sdef.get("is_custom", False))
                sub = f"{sdef['title']} · Пользовательский" if is_cust else f"{sdef['title']} · Встроенный"
                raw_data.append((dom, sub, False, True, True, sdef["id"]))

        self._sites_filtered_data = [
            row for row in raw_data
            if not query or query in row[0].lower() or query in row[1].lower()
        ]
        self._sites_rendered_count = 0
        self._sites_total_in_mode = len(raw_data)

        if not self._sites_filtered_data:
            msg = "Ничего не найдено" if query else "Список пуст"
            self.sites_list_lay.addWidget(ThemedLabel(self, msg, self.sites_list_host, font_spec=("Segoe UI", 12), text_color="#666670", pad_x=10, pad_y=14))
            self.sites_list_lay.addStretch(1)
            if query:
                self.sites_count_lbl.configure(text=f"Найдено: 0 (всего в списке: {self._sites_total_in_mode})")
            else:
                self.sites_count_lbl.configure(text=f"Всего записей: {self._sites_total_in_mode}")
            return

        self.sites_list_lay.addStretch(1)
        self.sites_scroll.verticalScrollBar().setValue(0)
        self._load_more_sites_rows(70)

    def _load_more_sites_rows(self, batch=60):
        total_f = len(self._sites_filtered_data)
        if self._sites_rendered_count >= total_f:
            return
        start = self._sites_rendered_count
        end = min(total_f, start + batch)
        mode = self._sites_mode
        insert_pos = max(0, self.sites_list_lay.count() - 1)

        for dom, sub, show_pin, pinned, can_del, key_val in self._sites_filtered_data[start:end]:
            row = DomainListRow(
                self, dom, subtitle=sub, show_pin=show_pin,
                pinned=pinned, can_delete=can_del, parent=self.sites_list_host
            )
            if show_pin and not pinned:
                row.pin_clicked.connect(lambda d=dom: (self.site_input_var.set(d), self._on_add_site("pin")))
            if can_del:
                row.delete_clicked.connect(lambda k=key_val, m=mode: self._delete_site_item(m, k))
            self.sites_list_lay.insertWidget(insert_pos, row)
            insert_pos += 1

        self._sites_rendered_count = end
        query = (self.sites_search_var.get() or "").strip()
        if query:
            self.sites_count_lbl.configure(text=f"Показано {end} из {total_f} (всего в списке: {self._sites_total_in_mode})")
        elif end < total_f:
            self.sites_count_lbl.configure(text=f"Загружено {end} из {total_f} · прокрутите вниз для остальных")
        else:
            self.sites_count_lbl.configure(text=f"Всего записей: {total_f}")

    def _on_sites_scroll(self, val):
        sb = self.sites_scroll.verticalScrollBar()
        mx = sb.maximum()
        if mx > 0 and val >= mx - 240:
            if self._sites_rendered_count < len(self._sites_filtered_data):
                self._load_more_sites_rows(70)

    def _delete_site_item(self, mode, key_val):
        if mode == "pinned":
            self._remove_from_home(key_val)
            return
        if isinstance(key_val, tuple) and len(key_val) == 2:
            fname, raw_dom = key_val
        else:
            fname = "list-general.txt" if mode == "general" else "list-exclude.txt"
            raw_dom = key_val
        if self._remove_domain_from_list(fname, raw_dom):
            self.log(f"Удален домен из {fname}: {raw_dom}")
            self._refresh_sites_list()
            if self.winws_running:
                self.toggle_winws(force_start=True)
            if self.winws_running:
                self.winws_restart_needed = True
                self._last_ui_states = None
                self.update_ui()

    def _fetch_cloud_text(self, filename):
        import requests
        ts = int(time.time())
        headers = {"Cache-Control": "no-cache", "Pragma": "no-cache", "User-Agent": "Mozilla/5.0"}
        for base in CLOUD_BASE_URLS:
            try:
                r = requests.get(f"{base}{filename}?t={ts}", timeout=6, headers=headers)
                if r.status_code == 200 and r.text and r.text.strip():
                    head = r.text.lstrip()[:20].lower()
                    if not head.startswith("<!doctype") and not head.startswith("<html"):
                        return r.text
            except Exception:
                pass
        return None

    def sync_cloud_database(self, include_methods=True, include_lists=True, silent=False):
        if getattr(self, "_updating_lists", False):
            return
        self._updating_lists = True
        if not silent:
            if include_lists and hasattr(self, "btn_cloud_lists") and self.btn_cloud_lists:
                self.btn_cloud_lists.configure(state="disabled", text="Обновление...")
            if include_methods and hasattr(self, "btn_sync_db") and self.btn_sync_db:
                self.btn_sync_db.configure(state="disabled", text="ОБНОВЛЕНИЕ БАЗЫ...")

        def _worker():
            import hashlib
            from bin.wgo.method_engine import sanitize_method_name, validate_winws_args
            methods_updated = False
            methods_count = 0
            active_changed = False
            total_added = 0
            any_ok = False

            if include_methods:
                raw_m = self._fetch_cloud_text("methods.txt")
                if raw_m:
                    parsed = {}
                    for line in raw_m.splitlines():
                        st = line.strip()
                        if not st or st[0] not in ("'", '"'):
                            continue
                        q = st[0]
                        parts = st[1:].split(q, 1)
                        if len(parts) == 2:
                            k = sanitize_method_name(parts[0])
                            v = validate_winws_args(parts[1])
                            if k and v:
                                parsed[k] = v
                    if len(parsed) >= 5:
                        any_ok = True
                        methods_count = len(parsed)
                        norm_new = raw_m.replace("\r\n", "\n").replace("\r", "\n")
                        new_hash = hashlib.sha256(norm_new.strip().encode("utf-8")).hexdigest()
                        old_hash = ""
                        if os.path.exists(methods_file):
                            try:
                                with open(methods_file, "r", encoding="utf-8", errors="ignore") as rf:
                                    norm_old = rf.read().replace("\r\n", "\n").replace("\r", "\n")
                                    old_hash = hashlib.sha256(norm_old.strip().encode("utf-8")).hexdigest()
                            except Exception:
                                old_hash = ""
                        if new_hash != old_hash:
                            cur_name = self.method_var.get()
                            old_cmd = getattr(self, "builtin_methods", {}).get(cur_name, "")
                            tmp_p = methods_file + ".tmp"
                            try:
                                os.makedirs(lists_path, exist_ok=True)
                                with open(tmp_p, "w", encoding="utf-8", newline="\n") as wf:
                                    wf.write(norm_new)
                                os.replace(tmp_p, methods_file)
                                methods_updated = True
                                if cur_name in parsed and old_cmd and parsed[cur_name] != old_cmd:
                                    active_changed = True
                            except Exception:
                                try:
                                    if os.path.exists(tmp_p):
                                        os.remove(tmp_p)
                                except Exception:
                                    pass

            if include_lists:
                files = ["list-general.txt", "list-google.txt", "list-cf.txt", "ipset-all.txt", "hosts.txt"]
                for fn in files:
                    txt = self._fetch_cloud_text(fn)
                    if txt:
                        any_ok = True
                        for ln in txt.splitlines():
                            st = ln.strip()
                            if st and not st.startswith("#"):
                                if self._add_domain_to_list(fn, st):
                                    total_added += 1

            def _done():
                self._updating_lists = False
                if hasattr(self, "btn_cloud_lists") and self.btn_cloud_lists:
                    self.btn_cloud_lists.configure(state="normal", text="Обновить списки")
                if hasattr(self, "btn_sync_db") and self.btn_sync_db:
                    self.btn_sync_db.configure(state="normal", text="ОБНОВИТЬ БАЗУ МЕТОДОВ")

                if methods_updated:
                    self.refresh_methods_ui()
                    if active_changed and self.winws_running:
                        self.winws_restart_needed = True
                        self._last_ui_states = None
                        self.update_ui()
                if total_added > 0 and hasattr(self, "_refresh_sites_list"):
                    self._refresh_sites_list()

                if any_ok:
                    parts_msg = []
                    if methods_updated:
                        parts_msg.append(f"методы ({methods_count})")
                    if total_added > 0:
                        parts_msg.append(f"+{total_added} записей в списки")
                    if parts_msg:
                        msg = "База обновлена без переустановки: " + ", ".join(parts_msg)
                        self.log(msg, tag="success")
                        if hasattr(self, "sites_status_lbl") and self.sites_status_lbl:
                            self.sites_status_lbl.configure(text=msg, text_color="#2eb82e")
                    elif not silent:
                        msg = "Методы и списки уже актуальны" if include_methods else "Списки уже актуальны"
                        self.log(msg, tag="success")
                        if hasattr(self, "sites_status_lbl") and self.sites_status_lbl:
                            self.sites_status_lbl.configure(text=msg, text_color="#2eb82e")
                elif not silent:
                    msg = "Не удалось загрузить базу с GitHub"
                    self.log(msg, tag="error")
                    if hasattr(self, "sites_status_lbl") and self.sites_status_lbl:
                        self.sites_status_lbl.configure(text=msg, text_color="#ff4b4b")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def update_lists_from_github(self):
        self.sync_cloud_database(include_methods=False, include_lists=True, silent=False)

    def _build_diag_page(self, card_color, border_color, hover_color, text_color):
        wrap = QWidget(self.main_stack)
        wrap.setStyleSheet("background: transparent;")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(22, 18, 22, 18)
        wl.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        hdr.setSpacing(12)
        hdr.addWidget(ThemedLabel(self, "Диагностика", wrap, font_spec=("Segoe UI", 18, "bold"), text_color=text_color))
        hdr.addStretch(1)
        self.diag_segment = SegmentedControl(
            self,
            [("system", "Проверка ПК"), ("site", "Кто блокирует?"), ("tracker", "Поиск доменов")],
            accent_color=self.temp_accent_color, parent=wrap, height=34
        )
        self.diag_segment.setFixedWidth(444)
        self.diag_segment.changed.connect(self._switch_diag_tab)
        hdr.addWidget(self.diag_segment)
        wl.addLayout(hdr)

        self.diag_stack = SlidingStackedWidget(self, wrap, orientation="horizontal", duration_ms=170, bg_color=("#f2f2f2", "#080808"))
        self.diag_stack.setStyleSheet("background: transparent;")

        p_sys = QWidget(self.diag_stack)
        p_sys.setStyleSheet("background: transparent;")
        ps_lay = QVBoxLayout(p_sys)
        ps_lay.setContentsMargins(0, 0, 0, 0)
        ps_lay.setSpacing(12)

        checks_card = RoundedFrame(self, p_sys, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=18)
        cc_lay = QVBoxLayout(checks_card)
        cc_lay.setContentsMargins(20, 16, 20, 16)
        cc_lay.setSpacing(0)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(2, 0, 2, 14)
        top_bar.setSpacing(10)
        self.diag_sum_title = ThemedLabel(self, "Проверка ПК и сети", checks_card, font_spec=("Segoe UI", 15, "bold"), text_color=text_color)
        top_bar.addWidget(self.diag_sum_title)
        top_bar.addStretch(1)

        self.btn_diag_flush_dns = StyledButton(
            self, text="Сбросить DNS", command=self._diag_flush_dns, parent=checks_card,
            fg_color="transparent", border_width=0,
            text_color=("#52525e", "#9a9aa8"), hover_color=("#dcdce4", "#181820"),
            height=34, width=116, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        top_bar.addWidget(self.btn_diag_flush_dns)

        self.btn_diag_run_sys = StyledButton(
            self, text="Запустить проверку", command=self.run_system_diag, parent=checks_card,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=34, width=164, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        top_bar.addWidget(self.btn_diag_run_sys)
        cc_lay.addLayout(top_bar)

        t_sep = RoundedFrame(self, checks_card, fg_color=("#dadAE2", "#1a1a20"))
        t_sep.setFixedHeight(1)
        cc_lay.addWidget(t_sep)

        self._diag_sys_rows = {}
        init_checks = [
            ("driver", "Драйвер обхода"),
            ("conflicts", "Конфликты и VPN"),
            ("dns", "DNS и файл hosts"),
            ("whitelist", "Белые списки (ТСПУ)"),
            ("services", "YouTube, Discord и X")
        ]
        for idx, (cid, ctitle) in enumerate(init_checks):
            row_w = QWidget(checks_card)
            row_w.setStyleSheet("background: transparent;")
            row_w.setFixedHeight(64)
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(2, 6, 2, 6)
            rl.setSpacing(12)

            dot = ThemedLabel(self, "●", row_w, font_spec=("Segoe UI", 13), text_color="#52525e", align=Qt.AlignmentFlag.AlignCenter)
            dot.setFixedWidth(18)
            rl.addWidget(dot)

            t_lbl = ThemedLabel(self, ctitle, row_w, font_spec=("Segoe UI", 14, "bold"), text_color=text_color)
            t_lbl.setFixedWidth(210)
            rl.addWidget(t_lbl)

            d_lbl = ThemedLabel(self, "Нажмите «Запустить проверку»" if idx == 0 else "—", row_w, font_spec=("Segoe UI", 13), text_color=("#52525e", "#a4a4b4"))
            rl.addWidget(d_lbl, 1)

            fix_btn = StyledButton(
                self, text="Исправить", command=lambda c=cid: self._run_diag_fix(c), parent=row_w,
                fg_color=("#dcdce4", "#1b1b23"), border_width=0,
                text_color=("#22222a", "#e4e4ee"), hover_color=("#d0d0dc", "#262632"),
                height=30, width=136, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
            )
            fix_btn.hide()
            rl.addWidget(fix_btn)

            cc_lay.addWidget(row_w)
            if idx < len(init_checks) - 1:
                sep = RoundedFrame(self, checks_card, fg_color=("#dadAE2", "#17171d"))
                sep.setFixedHeight(1)
                cc_lay.addWidget(sep)
            self._diag_sys_rows[cid] = {"dot": dot, "detail": d_lbl, "btn": fix_btn, "fix": None}

        cc_lay.addStretch(1)
        ps_lay.addWidget(checks_card, 1)
        self.diag_stack.addWidget(p_sys)

        p_site = QWidget(self.diag_stack)
        p_site.setStyleSheet("background: transparent;")
        psi_lay = QVBoxLayout(p_site)
        psi_lay.setContentsMargins(0, 0, 0, 0)
        psi_lay.setSpacing(12)

        sbar = RoundedFrame(self, p_site, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=12)
        sbar.setFixedHeight(46)
        sb_l = QHBoxLayout(sbar)
        sb_l.setContentsMargins(8, 5, 6, 5)
        sb_l.setSpacing(6)
        self.diag_site_var = ObservableVar("")
        self.diag_site_entry = StyledEntry(
            self, self.diag_site_var, parent=sbar, width=300, height=34, corner_radius=8,
            font_spec=("Segoe UI", 14), fg_color="transparent", border_color="transparent"
        )
        self.diag_site_entry.setFixedWidth(16777215)
        self.diag_site_entry.setPlaceholderText("Введите сайт, например chatgpt.com или discord.com")
        self.diag_site_entry.returnPressed.connect(self.run_site_analysis)
        sb_l.addWidget(self.diag_site_entry, 1)

        self.btn_diag_analyze = StyledButton(
            self, text="Проверить", command=self.run_site_analysis, parent=sbar,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=34, width=116, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        sb_l.addWidget(self.btn_diag_analyze)
        psi_lay.addWidget(sbar)

        verdict_card = RoundedFrame(self, p_site, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=18)
        vl = QVBoxLayout(verdict_card)
        vl.setContentsMargins(22, 20, 22, 20)
        vl.setSpacing(14)

        vh = QHBoxLayout()
        vh.setSpacing(10)
        self.diag_verdict_badge = ThemedLabel(
            self, "ГОТОВ", verdict_card, font_spec=("Segoe UI", 12, "bold"),
            fg_color=("#dcdce4", "#181820"), text_color="#9a9aa8",
            corner_radius=6, pad_x=10, pad_y=4
        )
        vh.addWidget(self.diag_verdict_badge)
        self.diag_verdict_title = ThemedLabel(self, "Узнайте, кто блокирует сайт", verdict_card, font_spec=("Segoe UI", 16, "bold"), text_color=text_color)
        vh.addWidget(self.diag_verdict_title, 1)
        vl.addLayout(vh)

        self.diag_verdict_desc = ThemedLabel(
            self,
            "Покажет, режет ли доступ провайдер в РФ (поможет обход WGo) или сам сайт снаружи (нужен VPN).",
            verdict_card, font_spec=("Segoe UI", 13), text_color=("#52525e", "#a4a4b4"), wrap=True
        )
        vl.addWidget(self.diag_verdict_desc)

        v_sep = RoundedFrame(self, verdict_card, fg_color=("#dadAE2", "#1a1a20"))
        v_sep.setFixedHeight(1)
        vl.addWidget(v_sep)

        stages_row = QHBoxLayout()
        stages_row.setSpacing(14)
        self._diag_stage_cards = {}
        for skey, stitle in [("dns", "DNS"), ("tcp", "TCP"), ("tls", "TLS / SNI"), ("http", "HTTP")]:
            col_w = QWidget(verdict_card)
            col_w.setStyleSheet("background: transparent;")
            cl = QVBoxLayout(col_w)
            cl.setContentsMargins(0, 4, 0, 4)
            cl.setSpacing(5)
            sh = QHBoxLayout()
            sh.setSpacing(6)
            sdot = ThemedLabel(self, "●", col_w, font_spec=("Segoe UI", 11), text_color="#52525e")
            sh.addWidget(sdot)
            sh.addWidget(ThemedLabel(self, stitle, col_w, font_spec=("Segoe UI", 12, "bold"), text_color="#8a8a98"))
            sh.addStretch(1)
            cl.addLayout(sh)
            sval = ThemedLabel(self, "—", col_w, font_spec=("Consolas", 12), text_color=("#33333a", "#d4d4e0"), wrap=True)
            cl.addWidget(sval)
            stages_row.addWidget(col_w, 1)
            self._diag_stage_cards[skey] = {"dot": sdot, "val": sval}
        vl.addLayout(stages_row)

        self.diag_verdict_meta = ThemedLabel(self, "", verdict_card, font_spec=("Segoe UI", 12), text_color="#787886")
        vl.addWidget(self.diag_verdict_meta)
        vl.addStretch(1)

        va_row = QHBoxLayout()
        va_row.setSpacing(10)
        self.btn_diag_add_bypass = StyledButton(
            self, text="+ Добавить в обход", command=self._diag_add_analyzed_to_bypass, parent=verdict_card,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=34, width=164, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        self.btn_diag_add_bypass.hide()
        va_row.addWidget(self.btn_diag_add_bypass)

        self.btn_diag_quick_tune = StyledButton(
            self, text="Подобрать метод", command=self._diag_tune_analyzed_site, parent=verdict_card,
            fg_color=("#dcdce4", "#1b1b23"), border_width=1, border_color=("#c4c4d2", "#2b2b38"),
            text_color=("#18181b", "#e8e8f2"), hover_color=("#d0d0dc", "#262634"),
            height=34, width=164, font_spec=("Segoe UI", 13, "bold"), corner_radius=8
        )
        self.btn_diag_quick_tune.hide()
        va_row.addWidget(self.btn_diag_quick_tune)
        va_row.addStretch(1)
        vl.addLayout(va_row)

        psi_lay.addWidget(verdict_card, 1)
        self._last_analyzed_host = ""
        self.diag_stack.addWidget(p_site)

        p_trk = QWidget(self.diag_stack)
        p_trk.setStyleSheet("background: transparent;")
        pt_lay = QHBoxLayout(p_trk)
        pt_lay.setContentsMargins(0, 0, 0, 0)
        pt_lay.setSpacing(12)

        apps_card = RoundedFrame(self, p_trk, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=16)
        apps_card.setFixedWidth(236)
        ac_lay = QVBoxLayout(apps_card)
        ac_lay.setContentsMargins(10, 12, 10, 10)
        ac_lay.setSpacing(8)

        ac_lay.addWidget(ThemedLabel(self, "Выберите программу", apps_card, font_spec=("Segoe UI", 12, "bold"), text_color="#8a8a98", pad_x=4))

        sr_row = QHBoxLayout()
        sr_row.setSpacing(6)
        self.trk_app_search_var = ObservableVar("")
        self.trk_app_search_entry = StyledEntry(
            self, self.trk_app_search_var, parent=apps_card, width=160, height=32, corner_radius=8,
            font_spec=("Segoe UI", 12), fg_color=("#ffffff", "#141419"), border_color=("#d4d4dc", "#202028")
        )
        self.trk_app_search_entry.setFixedWidth(16777215)
        self.trk_app_search_entry.setPlaceholderText("Поиск...")
        self.trk_app_search_var.trace_add("write", lambda *a: self._render_tracker_apps_list())
        sr_row.addWidget(self.trk_app_search_entry, 1)

        self.btn_trk_refresh = StyledButton(
            self, text="↻", command=self._refresh_tracker_apps, parent=apps_card,
            fg_color=("#e0e0e8", "#16161d"), border_width=0,
            text_color=("#44444e", "#a4a4b2"), hover_color=("#d4d4de", "#22222c"),
            height=32, width=32, font_spec=("Segoe UI", 15, "bold"), corner_radius=8
        )
        self.btn_trk_refresh.setToolTip("Обновить список программ")
        sr_row.addWidget(self.btn_trk_refresh)
        ac_lay.addLayout(sr_row)

        self.trk_apps_scroll = SmoothScrollArea(self, apps_card, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        self.trk_apps_host = QWidget(self.trk_apps_scroll)
        self.trk_apps_host.setStyleSheet("background: transparent;")
        self.trk_apps_lay = QVBoxLayout(self.trk_apps_host)
        self.trk_apps_lay.setContentsMargins(0, 0, 4, 2)
        self.trk_apps_lay.setSpacing(2)
        self.trk_apps_lay.addStretch(1)
        self.trk_apps_scroll.setWidget(self.trk_apps_host)
        ac_lay.addWidget(self.trk_apps_scroll, 1)
        pt_lay.addWidget(apps_card)

        tcard = RoundedFrame(self, p_trk, fg_color=card_color, border_color=border_color, border_width=1, corner_radius=16)
        tc_lay = QVBoxLayout(tcard)
        tc_lay.setContentsMargins(16, 12, 16, 12)
        tc_lay.setSpacing(8)

        th_row = QHBoxLayout()
        th_row.setContentsMargins(2, 0, 2, 2)
        th_row.setSpacing(10)
        self.trk_sel_icon = QLabel(tcard)
        self.trk_sel_icon.setFixedSize(22, 22)
        self.trk_sel_icon.setStyleSheet("background: transparent;")
        self.trk_sel_icon.hide()
        th_row.addWidget(self.trk_sel_icon)

        th_txt = QVBoxLayout()
        th_txt.setSpacing(2)
        self.trk_sel_title = ThemedLabel(self, "Все программы", tcard, font_spec=("Segoe UI", 14, "bold"), text_color=text_color)
        trk_st_row = QHBoxLayout()
        trk_st_row.setContentsMargins(0, 0, 0, 0)
        trk_st_row.setSpacing(5)
        self.trk_live_dot = LivePulseDot(self, color="#55555e", active=False, size=12, parent=tcard)
        trk_st_row.addWidget(self.trk_live_dot)
        self.diag_trk_status = ThemedLabel(self, "Нажмите «Начать поиск»", tcard, font_spec=("Segoe UI", 12), text_color="#8a8a98")
        trk_st_row.addWidget(self.diag_trk_status)
        trk_st_row.addStretch(1)
        th_txt.addWidget(self.trk_sel_title)
        th_txt.addLayout(trk_st_row)
        th_row.addLayout(th_txt, 1)

        self.btn_trk_clear = StyledButton(
            self, text="Очистить", command=self._clear_tracked_domains, parent=tcard,
            fg_color="transparent", border_width=0,
            text_color="#8a8a98", hover_color=("#dcdce4", "#181820"),
            height=34, width=82, font_spec=("Segoe UI", 12), corner_radius=8
        )
        th_row.addWidget(self.btn_trk_clear)

        self.btn_trk_toggle = StyledButton(
            self, text="Начать поиск", command=self.toggle_app_tracker, parent=tcard,
            fg_color=("#dcdce4", "#1f1f27"), hover_color=("#d0d0dc", "#2a2a35"),
            border_width=0, text_color=("#111111", "#ffffff"),
            height=34, width=124, font_spec=("Segoe UI", 12, "bold"), corner_radius=8
        )
        th_row.addWidget(self.btn_trk_toggle)
        tc_lay.addLayout(th_row)

        tsep_top = RoundedFrame(self, tcard, fg_color=("#dadAE2", "#17171d"))
        tsep_top.setFixedHeight(1)
        tc_lay.addWidget(tsep_top)

        self.diag_tracker_scroll = SmoothScrollArea(self, tcard, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        self.diag_tracker_host = QWidget(self.diag_tracker_scroll)
        self.diag_tracker_host.setStyleSheet("background: transparent;")
        self.diag_tracker_lay = QVBoxLayout(self.diag_tracker_host)
        self.diag_tracker_lay.setContentsMargins(0, 0, 6, 4)
        self.diag_tracker_lay.setSpacing(0)
        self.diag_tracker_lay.addWidget(ThemedLabel(
            self, "Выберите программу слева и нажмите «Начать поиск».",
            self.diag_tracker_host, font_spec=("Segoe UI", 13), text_color="#787886", pad_x=10, pad_y=18
        ))
        self.diag_tracker_lay.addStretch(1)
        self.diag_tracker_scroll.setWidget(self.diag_tracker_host)
        tc_lay.addWidget(self.diag_tracker_scroll, 1)

        tsep = RoundedFrame(self, tcard, fg_color=("#dadAE2", "#17171d"))
        tsep.setFixedHeight(1)
        tc_lay.addWidget(tsep)

        tf_row = QHBoxLayout()
        tf_row.setContentsMargins(2, 2, 2, 0)
        tf_row.setSpacing(8)
        self.diag_trk_counts = ThemedLabel(self, "Найдено: 0", tcard, font_spec=("Segoe UI", 12), text_color="#8a8a98")
        tf_row.addWidget(self.diag_trk_counts)
        tf_row.addStretch(1)
        self.btn_trk_add_all_blocked = StyledButton(
            self, text="Добавить все в обход", command=self._add_all_blocked_tracked, parent=tcard,
            fg_color=("#dcdce4", "#1b1b23"), border_width=0,
            text_color=("#22222a", "#e4e4ee"), hover_color=("#d0d0dc", "#262632"),
            height=28, width=186, font_spec=("Segoe UI", 12, "bold"), corner_radius=7
        )
        self.btn_trk_add_all_blocked.hide()
        tf_row.addWidget(self.btn_trk_add_all_blocked)
        tc_lay.addLayout(tf_row)

        pt_lay.addWidget(tcard, 1)
        self.diag_stack.addWidget(p_trk)

        wl.addWidget(self.diag_stack, 1)

        self._app_tracker = None
        self._tracked_domains = {}
        self._tracked_lock = threading.Lock()
        self._tracker_rows = {}
        self._tracker_empty_lbl = None
        self._tracker_gen_set = set()
        self._tracker_probe_pool = None
        self._tracker_apps_data = []
        self._tracker_selected_key = "__all__"
        self._tracker_app_rows = {}
        self._exe_icon_cache = {}
        self._tracker_rebuild_timer = QTimer(self)
        self._tracker_rebuild_timer.setSingleShot(True)
        self._tracker_rebuild_timer.setInterval(180)
        self._tracker_rebuild_timer.timeout.connect(self._rebuild_tracker_list)
        self._diag_running_sys = False
        self._diag_running_site = False
        return wrap

    def _switch_diag_tab(self, key):
        tab_map = {"system": 0, "site": 1, "tracker": 2}
        idx = tab_map.get(key, 0)
        if key == "tracker":
            self._refresh_tracker_apps()
        if hasattr(self, "diag_stack") and self.diag_stack:
            self.diag_stack.slide_to(idx)

    def _diag_flush_dns(self):
        def _w():
            try:
                subprocess.run(["ipconfig", "/flushdns"], capture_output=True, creationflags=0x08000000, timeout=5)
                self.after(0, lambda: self.log("Кэш DNS Windows очищен", tag="success"))
                self.after(0, lambda: self.diag_sum_title.configure(text="DNS-кэш Windows очищен"))
            except Exception as e:
                self.after(0, lambda err=e: self.log(f"Ошибка очистки DNS: {err}", tag="error"))
        threading.Thread(target=_w, daemon=True).start()

    def run_system_diag(self):
        if getattr(self, "_diag_running_sys", False):
            return
        self._diag_running_sys = True
        self.btn_diag_run_sys.configure(state="disabled", text="Проверка...")
        self.diag_sum_title.configure(text="Идет проверка...")
        for info in self._diag_sys_rows.values():
            info["dot"].configure(text_color="#f1c40f")
            info["detail"].configure(text="Проверка...")
            info["btn"].hide()

        def _worker():
            from bin.wgo.diagnostics import run_system_diagnostics
            items = run_system_diagnostics(bin_path, lists_path, hosts_path, self.winws_running, self.tg_running)

            def _apply():
                self._diag_running_sys = False
                self.btn_diag_run_sys.configure(state="normal", text="Запустить проверку")
                err_cnt = 0
                warn_cnt = 0
                col_map = {"ok": "#2eb82e", "warn": "#f1c40f", "error": "#ff4b4b"}
                fix_labels = {
                    "restart_driver": "Сбросить драйвер",
                    "flush_dns": "Сбросить DNS",
                    "start_dpi": "Включить обход",
                    "auto_tune": "Авто-подбор"
                }
                for it in items:
                    row = self._diag_sys_rows.get(it["id"])
                    if not row:
                        continue
                    st = it["status"]
                    if st == "error":
                        err_cnt += 1
                    elif st == "warn":
                        warn_cnt += 1
                    row["dot"].configure(text_color=col_map.get(st, "#888894"))
                    row["detail"].configure(text=it["detail"])
                    row["fix"] = it.get("fix")
                    if it.get("fix") and it["fix"] in fix_labels and st != "ok":
                        row["btn"].configure(text=fix_labels[it["fix"]])
                        row["btn"].show()
                    else:
                        row["btn"].hide()
                if err_cnt > 0:
                    self.diag_sum_title.configure(text=f"Найдены проблемы ({err_cnt})")
                    self.log(f"Диагностика: ошибок {err_cnt}, замечаний {warn_cnt}", tag="error")
                elif warn_cnt > 0:
                    self.diag_sum_title.configure(text=f"Есть замечания ({warn_cnt})")
                    self.log(f"Диагностика: замечаний {warn_cnt}", tag="warn")
                else:
                    self.diag_sum_title.configure(text="Все в норме")
                    self.log("Диагностика: проблем не найдено", tag="success")

            self.after(0, _apply)

        threading.Thread(target=_worker, daemon=True).start()

    def _run_diag_fix(self, check_id):
        row = self._diag_sys_rows.get(check_id)
        if not row or not row.get("fix"):
            return
        fix = row["fix"]
        if fix == "flush_dns":
            self._diag_flush_dns()
            self.after(600, self.run_system_diag)
        elif fix == "restart_driver":
            def _rst():
                self.stop_winws_service()
                self.after(300, self.run_system_diag)
            threading.Thread(target=_rst, daemon=True).start()
        elif fix == "start_dpi":
            if not self.winws_running:
                self.toggle_winws(force_start=True)
            self.after(1400, self.run_system_diag)
        elif fix == "auto_tune":
            self.switch_page(0)
            self.after(150, self.auto_tune_methods)

    def _open_site_analysis_for(self, domain):
        self.switch_page(3)
        self.diag_segment.set_current("site", emit=True)
        self.diag_site_var.set(domain)
        self.run_site_analysis()

    def run_site_analysis(self):
        if getattr(self, "_diag_running_site", False):
            return
        raw = (self.diag_site_var.get() or "").strip()
        from bin.wgo.diagnostics import normalize_domain_input, analyze_domain
        host = normalize_domain_input(raw)
        if not host:
            self.diag_verdict_badge.configure(text="ОШИБКА", text_color="#ff4b4b", fg_color=("#fee2e2", "#2b1215"))
            self.diag_verdict_title.configure(text="Введите корректный домен")
            self.diag_verdict_desc.configure(text="Например: chatgpt.com, discord.com, instagram.com или ссылка https://...")
            return

        self._diag_running_site = True
        self._last_analyzed_host = host
        self.btn_diag_analyze.configure(state="disabled", text="Проверка...")
        self.btn_diag_add_bypass.hide()
        self.btn_diag_quick_tune.hide()
        self.diag_verdict_badge.configure(text="АНАЛИЗ", text_color="#f1c40f", fg_color=("#fef3c7", "#2b220d"))
        self.diag_verdict_title.configure(text=f"Проверяем {host}...")
        self.diag_verdict_desc.configure(text="DNS, TCP, TLS/SNI и HTTP")
        self.diag_verdict_meta.configure(text="")
        for sc in self._diag_stage_cards.values():
            sc["dot"].configure(text_color="#f1c40f")
            sc["val"].configure(text="...")

        def _worker():
            res = analyze_domain(host, lists_path)

            def _apply():
                self._diag_running_site = False
                self.btn_diag_analyze.configure(state="normal", text="Проверить")
                if "error" in res:
                    self.diag_verdict_title.configure(text=res["error"])
                    return
                st_cols = {"ok": "#2eb82e", "warn": "#f1c40f", "fail": "#ff4b4b", "skip": "#52525e"}
                for sk in ("dns", "tcp", "tls", "http"):
                    st_d = res[sk]
                    self._diag_stage_cards[sk]["dot"].configure(text_color=st_cols.get(st_d["status"], "#52525e"))
                    self._diag_stage_cards[sk]["val"].configure(text=st_d["detail"])

                vc = res["verdict_code"]
                if vc == "ok":
                    b_txt, b_col, b_bg = "ДОСТУПЕН", ("#15803d", "#2eb82e"), ("#e6ffe6", "#112416")
                elif vc in ("rf_dpi", "rf_dns", "rf_ip", "rf_16k"):
                    b_txt, b_col, b_bg = "БЛОК В РФ", ("#dc2626", "#ff4b4b"), ("#fee2e2", "#2b1215")
                elif vc in ("foreign_geo", "waf"):
                    b_txt, b_col, b_bg = "БЛОК СНАРУЖИ", ("#b45309", "#f59e0b"), ("#fef3c7", "#2b200d")
                else:
                    b_txt, b_col, b_bg = "ОШИБКА", ("#dc2626", "#ff4b4b"), ("#fee2e2", "#2b1215")

                self.diag_verdict_badge.configure(text=b_txt, text_color=b_col, fg_color=b_bg)
                self.diag_verdict_title.configure(text=res["verdict_title"])
                self.diag_verdict_desc.configure(text=res["verdict_desc"])
                in_g = "в списке обхода" if res["in_general"] else "не в списке обхода"
                ex_s = " · в исключениях" if res["in_exclude"] else ""
                self.diag_verdict_meta.configure(text=f"{res['host']} · {in_g}{ex_s}")

                if res.get("can_add_bypass"):
                    self.btn_diag_add_bypass.configure(text="Добавить в обход", state="normal")
                    self.btn_diag_add_bypass.show()
                else:
                    self.btn_diag_add_bypass.hide()

                if vc in ("rf_dpi", "rf_ip", "rf_16k", "ok"):
                    self.btn_diag_quick_tune.show()
                else:
                    self.btn_diag_quick_tune.hide()

                self.log(f"Анализ {res['host']}: {res['verdict_title']}")

            self.after(0, _apply)

        threading.Thread(target=_worker, daemon=True).start()

    def _diag_add_analyzed_to_bypass(self):
        dom = getattr(self, "_last_analyzed_host", "")
        if not dom:
            return
        added = self._add_domain_to_list("list-general.txt", dom)
        if added:
            self.log(f"Домен добавлен в обход: {dom}", tag="success")
            self.btn_diag_add_bypass.configure(text="Применяем...", state="disabled")
            self._refresh_sites_list()
            if self.winws_running:
                self.diag_verdict_meta.configure(text=f"{dom} добавлен · перезапускаем обход и перепроверяем...")
                self.toggle_winws(force_start=True)
                self.after(1500, lambda: (
                    self.btn_diag_add_bypass.configure(text="Добавлено", state="disabled"),
                    self.run_site_analysis()
                ))
            else:
                self.btn_diag_add_bypass.configure(text="Добавлено", state="disabled")
                self.diag_verdict_meta.configure(text=f"{dom} добавлен в список · включите Обход DPI на Главной")
        else:
            self.btn_diag_add_bypass.configure(text="Уже в списке", state="disabled")

    def _diag_tune_analyzed_site(self):
        dom = getattr(self, "_last_analyzed_host", "")
        if not dom:
            return
        if self.is_testing:
            self.diag_verdict_meta.configure(text="Подбор уже запущен, подождите...")
            return
        self._add_domain_to_list("list-general.txt", dom)
        self._refresh_sites_list()
        self.btn_diag_quick_tune.configure(state="disabled", text="Подбор...")
        self.diag_verdict_meta.configure(text=f"Подбираем рабочий метод под {dom}...")
        sdef = {"id": "diag_tmp", "title": dom, "url": f"https://{dom}", "probe_urls": [f"https://{dom}"]}

        def _on_prog(idx, tot, m_name):
            self.btn_diag_quick_tune.configure(text=f"Подбор {idx}/{tot}")
            self.diag_verdict_meta.configure(text=f"Тестируем [{idx}/{tot}]: {m_name}...")

        def _on_done(found_name, best_ms):
            self.btn_diag_quick_tune.configure(state="normal", text="Подобрать метод")
            if found_name:
                self.diag_verdict_meta.configure(text=f"Подобран {found_name} ({best_ms} ms) · проверяем доступ...")
                self.after(1200, self.run_site_analysis)
            else:
                self.diag_verdict_meta.configure(text=f"Готовые методы не пробили {dom} · попробуйте «Свой метод -> Генератор»")

        self.quick_tune_service(sdef, on_progress=_on_prog, on_done=_on_done)

    def _bgra_to_pixmap(self, exe_path, bgra=None, size=20):
        key = ((exe_path or "").lower(), size)
        if key in self._exe_icon_cache:
            return self._exe_icon_cache[key]
        if bgra is None and exe_path:
            from bin.wgo.diagnostics import extract_exe_icon_bgra
            bgra = extract_exe_icon_bgra(exe_path)
        pix = None
        if bgra is not None:
            try:
                w, h, raw = bgra
                img = QImage(raw, w, h, w * 4, QImage.Format.Format_ARGB32).copy()
                if not img.isNull():
                    if w != size or h != size:
                        img = img.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    pix = QPixmap.fromImage(img)
            except Exception:
                pix = None
        if exe_path:
            self._exe_icon_cache[key] = pix
        return pix

    def _refresh_tracker_apps(self):
        if getattr(self, "_refreshing_trk_apps", False):
            return
        self._refreshing_trk_apps = True

        def _w():
            from bin.wgo.diagnostics import list_trackable_apps
            apps = list_trackable_apps()

            def _apply():
                self._refreshing_trk_apps = False
                self._tracker_apps_data = apps
                self._render_tracker_apps_list()

            self.after(0, _apply)

        threading.Thread(target=_w, daemon=True).start()

    def _render_tracker_apps_list(self):
        if not hasattr(self, "trk_apps_lay"):
            return
        while self.trk_apps_lay.count():
            it = self.trk_apps_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._tracker_app_rows = {}
        q = (self.trk_app_search_var.get() or "").strip().lower()

        if not q or "все" in q or "all" in q:
            all_row = AppPickerRow(
                self, "__all__", "Все программы", is_all=True,
                selected=(self._tracker_selected_key == "__all__"),
                parent=self.trk_apps_host
            )
            all_row.setToolTip("Отслеживать все сетевые запросы на ПК")
            all_row.clicked.connect(lambda: self._select_tracker_app("__all__"))
            self.trk_apps_lay.addWidget(all_row)
            self._tracker_app_rows["__all__"] = all_row

        for app_info in self._tracker_apps_data:
            low = app_info["name"].lower()
            disp = app_info["display"]
            if q and q not in low and q not in disp.lower():
                continue
            pix = self._bgra_to_pixmap(app_info.get("exe", ""), app_info.get("icon_bgra"), 20)
            row = AppPickerRow(
                self, low, disp, pixmap=pix, has_net=app_info.get("has_net", False),
                selected=(self._tracker_selected_key == low),
                parent=self.trk_apps_host
            )
            row.setToolTip(app_info["name"])
            row.clicked.connect(lambda k=low: self._select_tracker_app(k))
            self.trk_apps_lay.addWidget(row)
            self._tracker_app_rows[low] = row

        self.trk_apps_lay.addStretch(1)

    def _select_tracker_app(self, key):
        was_running = bool(self._app_tracker and self._app_tracker.is_running())
        changed = (self._tracker_selected_key != key)
        self._tracker_selected_key = key
        for k, row in self._tracker_app_rows.items():
            row.set_selected(k == key)

        if key == "__all__":
            self.trk_sel_icon.hide()
            self.trk_sel_title.configure(text="Все программы")
        else:
            info = next((a for a in self._tracker_apps_data if a["name"].lower() == key), None)
            disp = info["display"] if info else key
            self.trk_sel_title.configure(text=disp)
            pix = self._bgra_to_pixmap(info.get("exe", "") if info else "", info.get("icon_bgra") if info else None, 22)
            if pix is not None:
                self.trk_sel_icon.setPixmap(pix)
                self.trk_sel_icon.show()
            else:
                self.trk_sel_icon.hide()

        if changed and was_running:
            self._stop_app_tracker()
            with self._tracked_lock:
                self._tracked_domains.clear()
            self._rebuild_tracker_list()
            self.toggle_app_tracker()
        elif changed:
            with self._tracked_lock:
                self._tracked_domains.clear()
            self._rebuild_tracker_list()

    def toggle_app_tracker(self):
        if self._app_tracker and self._app_tracker.is_running():
            self._stop_app_tracker()
            return
        from bin.wgo.diagnostics import AppDomainTracker
        import concurrent.futures

        key = self._tracker_selected_key
        if key == "__all__":
            target_exe, target_dir, disp_name = None, "", "Все программы"
        else:
            info = next((a for a in self._tracker_apps_data if a["name"].lower() == key), None)
            target_exe = info["name"] if info else key
            target_dir = info.get("dir", "") if info else ""
            disp_name = info["display"] if info else key

        self._tracker_gen_set = set()
        for lf in ("list-general.txt", "list-google.txt", "list-cf.txt"):
            for d in self._read_list_domains(lf):
                self._tracker_gen_set.add(d.lower())
        if self._tracker_probe_pool is None:
            self._tracker_probe_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4)

        self._app_tracker = AppDomainTracker(
            bin_path,
            on_domain_found=self._on_tracker_domain_found,
            on_status=lambda msg: self.after(0, lambda m=msg: self.diag_trk_status.configure(text=m, text_color="#2eb82e"))
        )
        self._app_tracker.start(target_exe=target_exe, target_dir=target_dir)
        self.btn_trk_toggle.configure(
            text="Остановить", fg_color=("#fee2e2", "#2b1215"), border_width=1,
            border_color="#e63946", text_color="#ff4b4b", hover_color=("#fecaca", "#3a161b")
        )
        self.trk_live_dot.set_state(True, "#2eb82e")
        self.diag_trk_status.configure(text="Поиск доменов активен", text_color="#2eb82e")
        self.log(f"Поиск доменов запущен: {disp_name}")

    def _stop_app_tracker(self):
        if self._app_tracker:
            try:
                self._app_tracker.stop()
            except Exception:
                pass
            self._app_tracker = None
        if hasattr(self, "btn_trk_toggle") and self.btn_trk_toggle:
            self.btn_trk_toggle.configure(
                text="Начать поиск", fg_color=("#dcdce4", "#1f1f27"),
                hover_color=("#d0d0dc", "#2a2a35"), border_width=0,
                text_color=("#111111", "#ffffff")
            )
        if hasattr(self, "trk_live_dot") and self.trk_live_dot:
            self.trk_live_dot.set_state(False, "#55555e")
        if hasattr(self, "diag_trk_status") and self.diag_trk_status:
            self.diag_trk_status.configure(text="Остановлен", text_color="#8a8a98")

    def _schedule_tracker_rebuild(self):
        if not self._alive:
            return
        if hasattr(self, "_tracker_rebuild_timer") and not self._tracker_rebuild_timer.isActive():
            self._tracker_rebuild_timer.start()

    def _on_tracker_domain_found(self, domain, proc_name, proc_exe, source):
        if not self._alive:
            return
        from bin.wgo.diagnostics import extract_exe_icon_bgra
        bgra = extract_exe_icon_bgra(proc_exe) if proc_exe else None
        with self._tracked_lock:
            if domain in self._tracked_domains:
                return
            bare = domain[4:] if domain.startswith("www.") and domain.count(".") >= 2 else domain
            in_bp = (
                domain in self._tracker_gen_set
                or bare in self._tracker_gen_set
                or any(domain.endswith("." + e) for e in self._tracker_gen_set)
            )
            self._tracked_domains[domain] = {
                "domain": domain, "proc": proc_name, "exe": proc_exe, "bgra": bgra, "source": source,
                "status_text": "...", "tone": "muted", "priority": 2,
                "in_bypass": in_bp
            }
        self.after(0, lambda: self.trk_live_dot.kick() if hasattr(self, "trk_live_dot") and self.trk_live_dot else None)
        self.after(0, self._schedule_tracker_rebuild)
        self._submit_tracker_probe(domain)

    def _submit_tracker_probe(self, domain):
        def _probe():
            from bin.wgo.diagnostics import quick_tls_probe
            ok, ms, err = quick_tls_probe(domain, "/", timeout=2.5)
            if ok:
                st_txt, tone, prio = f"{ms} ms", "ok", 3
            elif err == "foreign_geo":
                st_txt, tone, prio = "Снаружи", "geo", 1
            elif err in ("tls_rst", "tls_timeout", "tls_eof", "tls_err", "isp_page"):
                st_txt, tone, prio = "Блок в РФ", "rf", 0
            elif err in ("dns", "dns_stub"):
                st_txt, tone, prio = "Блок DNS", "rf", 0
            else:
                st_txt, tone, prio = "Нет ответа", "rf", 0
            with self._tracked_lock:
                if domain in self._tracked_domains:
                    self._tracked_domains[domain]["status_text"] = st_txt
                    self._tracked_domains[domain]["tone"] = tone
                    self._tracked_domains[domain]["priority"] = prio
            self.after(0, self._schedule_tracker_rebuild)
        if self._tracker_probe_pool:
            try:
                self._tracker_probe_pool.submit(_probe)
            except Exception:
                pass

    def _rebuild_tracker_list(self):
        if not hasattr(self, "diag_tracker_lay"):
            return
        with self._tracked_lock:
            all_items = sorted(self._tracked_domains.values(), key=lambda x: (x["priority"], x["domain"]))
        if not all_items:
            for row in list(self._tracker_rows.values()):
                self.diag_tracker_lay.removeWidget(row)
                row.hide()
                row.setParent(None)
                row.deleteLater()
            self._tracker_rows.clear()
            while self.diag_tracker_lay.count():
                it = self.diag_tracker_lay.takeAt(0)
                w = it.widget()
                if w is not None:
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()
            self._tracker_empty_lbl = ThemedLabel(
                self, "Выберите программу слева и нажмите «Начать поиск».",
                self.diag_tracker_host, font_spec=("Segoe UI", 13), text_color="#787886", pad_x=10, pad_y=18
            )
            self.diag_tracker_lay.addWidget(self._tracker_empty_lbl)
            self.diag_tracker_lay.addStretch(1)
            self.diag_trk_counts.configure(text="Найдено: 0")
            self.btn_trk_add_all_blocked.hide()
            return
        if self._tracker_empty_lbl is not None:
            self.diag_tracker_lay.removeWidget(self._tracker_empty_lbl)
            self._tracker_empty_lbl.hide()
            self._tracker_empty_lbl.setParent(None)
            self._tracker_empty_lbl.deleteLater()
            self._tracker_empty_lbl = None
        show_app = (self._tracker_selected_key == "__all__")
        rf_cnt = sum(1 for x in all_items if x["tone"] == "rf")
        rf_unadded = sum(1 for x in all_items if x["tone"] == "rf" and not x["in_bypass"])
        shown_items = all_items[:80]
        keep_keys = {it["domain"] for it in shown_items}
        for dk in list(self._tracker_rows.keys()):
            if dk not in keep_keys:
                old_row = self._tracker_rows.pop(dk)
                self.diag_tracker_lay.removeWidget(old_row)
                old_row.hide()
                old_row.setParent(None)
                old_row.deleteLater()
        while self.diag_tracker_lay.count():
            it = self.diag_tracker_lay.takeAt(0)
            if it.widget() is not None and it.widget() not in self._tracker_rows.values():
                w = it.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for item in shown_items:
            dom = item["domain"]
            pix = self._bgra_to_pixmap(item.get("exe", ""), item.get("bgra"), 18) if show_app else None
            row = self._tracker_rows.get(dom)
            if row is None:
                row = TrackedDomainRow(
                    self, dom, proc_name=item["proc"],
                    app_pixmap=pix, show_app=show_app,
                    status_text=item["status_text"], status_tone=item["tone"],
                    in_bypass=item["in_bypass"], parent=self.diag_tracker_host
                )
                row.add_clicked.connect(lambda d=dom: self._add_tracked_domain(d))
                row.analyze_clicked.connect(lambda d=dom: self._open_site_analysis_for(d))
                self._tracker_rows[dom] = row
            else:
                row.set_row_data(
                    item["status_text"], item["tone"], item["in_bypass"],
                    app_pixmap=pix, proc_name=item["proc"], show_app=show_app
                )
            self.diag_tracker_lay.addWidget(row)
        self.diag_tracker_lay.addStretch(1)
        if rf_cnt > 0:
            self.diag_trk_counts.configure(text=f"Найдено: {len(all_items)}, заблокировано: {rf_cnt}")
        else:
            self.diag_trk_counts.configure(text=f"Найдено: {len(all_items)}")
        if rf_unadded > 0:
            self.btn_trk_add_all_blocked.configure(text=f"Добавить все ({rf_unadded})")
            self.btn_trk_add_all_blocked.show()
        else:
            self.btn_trk_add_all_blocked.hide()

    def _add_tracked_domain(self, domain):
        clean_dom = domain[4:] if domain.startswith("www.") and domain.count(".") >= 2 else domain
        added = self._add_domain_to_list("list-general.txt", clean_dom)
        self._tracker_gen_set.add(clean_dom.lower())
        self._tracker_gen_set.add(domain.lower())
        with self._tracked_lock:
            if domain in self._tracked_domains:
                self._tracked_domains[domain]["in_bypass"] = True
                if self.winws_running:
                    self._tracked_domains[domain]["status_text"] = "Проверка..."
                    self._tracked_domains[domain]["tone"] = "muted"
        self._rebuild_tracker_list()
        if added:
            self.log(f"Домен из поиска добавлен в обход: {clean_dom}", tag="success")
            if getattr(self, "_sites_loaded", False):
                self._refresh_sites_list()
            if self.winws_running:
                self.toggle_winws(force_start=True)
                self.after(1500, lambda d=domain: self._submit_tracker_probe(d))

    def _add_all_blocked_tracked(self):
        added_cnt = 0
        reprobe_list = []
        with self._tracked_lock:
            targets = [dom for dom, item in self._tracked_domains.items() if item["tone"] == "rf" and not item["in_bypass"]]
        for dom in targets:
            clean_dom = dom[4:] if dom.startswith("www.") and dom.count(".") >= 2 else dom
            if self._add_domain_to_list("list-general.txt", clean_dom):
                added_cnt += 1
            self._tracker_gen_set.add(clean_dom.lower())
            self._tracker_gen_set.add(dom.lower())
            reprobe_list.append(dom)
            with self._tracked_lock:
                if dom in self._tracked_domains:
                    self._tracked_domains[dom]["in_bypass"] = True
                    if self.winws_running:
                        self._tracked_domains[dom]["status_text"] = "Проверка..."
                        self._tracked_domains[dom]["tone"] = "muted"
        self._rebuild_tracker_list()
        if added_cnt > 0:
            self.log(f"Добавлено заблокированных доменов в обход: {added_cnt}", tag="success")
            if getattr(self, "_sites_loaded", False):
                self._refresh_sites_list()
            if self.winws_running:
                self.toggle_winws(force_start=True)
                self.after(1600, lambda lst=list(reprobe_list): [self._submit_tracker_probe(d) for d in lst])

    def _clear_tracked_domains(self):
        with self._tracked_lock:
            self._tracked_domains.clear()
        if self._app_tracker:
            with self._app_tracker._lock:
                self._app_tracker._seen_domains.clear()
        self._rebuild_tracker_list()

    def _update_services_counter(self):
        return

    def _download_logo_file(self, filename, urls, round_clip=False):
        import requests
        from PyQt6.QtGui import QPainter, QPainterPath
        from PyQt6.QtCore import QRectF
        os.makedirs(logo_path, exist_ok=True)
        out = os.path.join(logo_path, filename)
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0"}
        for u in urls:
            try:
                r = requests.get(u, headers=headers, timeout=3.5)
                if r.status_code == 200 and len(r.content) > 200:
                    img = QImage()
                    if img.loadFromData(r.content) and not img.isNull() and img.width() >= 24:
                        sz = 128
                        scaled = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied).scaled(
                            sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                        )
                        if round_clip:
                            sq = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied).scaled(
                                sz, sz, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
                            )
                            if sq.width() != sz or sq.height() != sz:
                                sq = sq.copy((sq.width() - sz) // 2, (sq.height() - sz) // 2, sz, sz)
                            clipped = QImage(sz, sz, QImage.Format.Format_ARGB32_Premultiplied)
                            clipped.fill(Qt.GlobalColor.transparent)
                            p = QPainter(clipped)
                            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
                            path = QPainterPath()
                            path.addRoundedRect(QRectF(0, 0, sz, sz), sz * 0.24, sz * 0.24)
                            p.setClipPath(path)
                            p.drawImage(0, 0, sq)
                            p.end()
                            scaled = clipped
                        scaled.save(out, "PNG")
                        return out
            except Exception:
                pass
        return None

    def _ensure_service_logos_async(self):
        missing = []
        for sdef in self._all_service_defs():
            fp = os.path.join(logo_path, f"{sdef['id']}.png")
            if not os.path.exists(fp):
                missing.append(sdef)
        if not missing:
            return

        def _fetch_one(sdef):
            if not self._alive:
                return
            urls = list(sdef.get("logo_urls", []))
            dom = sdef.get("domain", "")
            if dom:
                y_url = f"https://favicon.yandex.net/favicon/v2/https://{dom}?size=120&stub=1"
                g_url = f"https://www.google.com/s2/favicons?domain={dom}&sz=128"
                d_url = f"https://icons.duckduckgo.com/ip3/{dom}.ico"
                if sdef.get("is_custom") and y_url not in urls:
                    urls.insert(0, y_url)
                elif y_url not in urls:
                    urls.append(y_url)
                if g_url not in urls:
                    urls.append(g_url)
                if d_url not in urls:
                    urls.append(d_url)
            saved = self._download_logo_file(f"{sdef['id']}.png", urls, round_clip=bool(sdef.get("round_logo", False)))
            if saved:
                sid = sdef["id"]
                self.after(0, lambda s=sid, p=saved: self.service_tiles[s].set_logo_path(p) if s in self.service_tiles else None)

        def _worker():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(missing))) as ex:
                list(ex.map(_fetch_one, missing))

        threading.Thread(target=_worker, daemon=True).start()

    def open_service_actions(self, sid, global_pos=None):
        sdef = next((d for d in self._all_service_defs() if d["id"] == sid), None)
        tile = self.service_tiles.get(sid)
        if not sdef or not tile:
            return
        if time.monotonic() - getattr(tile, "_last_popup_close_time", 0.0) < 0.25:
            return
        actions = []
        if sid == "telegram":
            actions.append(("Остановить прокси" if self.tg_running else "Запустить прокси", self.toggle_tg, "danger" if self.tg_running else "accent"))
            actions.append(("Открыть в Telegram", self.open_tg_link, None))
            actions.append(("Скопировать ссылку прокси", self.copy_tg_link, None))
            actions.append(None)
            actions.append(("Убрать с Главной", lambda s=sid: self._remove_from_home(s), "danger"))
        else:
            actions.append((f"Проверить {sdef['title']}", lambda d=sdef: self.probe_single_service(d), None))
            actions.append((f"Быстрый подбор под {sdef['title']}", lambda d=sdef: self.quick_tune_service(d), "accent"))
            if sid == "discord":
                gf_on = bool(self.game_filter_var.get())
                actions.append((f"Голосовой UDP-фильтр: {'Вкл' if gf_on else 'Выкл'}", self._toggle_discord_udp_quick, None))
                actions.append(("Очистить кэш Discord", self.clear_discord_cache, None))
            actions.append((f"Открыть {sdef['title']} в браузере", lambda u=sdef["url"]: _open_url(u), None))
            actions.append(None)
            if not sdef.get("is_custom"):
                is_en = tile.is_service_enabled()
                actions.append((
                    "Исключить из обхода" if is_en else "Вернуть в обход",
                    lambda s=sid: self.toggle_service_tile(s),
                    "muted" if is_en else "accent"
                ))
            actions.append(("Убрать с Главной", lambda s=sid: self._remove_from_home(s), "danger"))

        popup = ActionPopupMenu(self, tile, sdef["title"], actions, accent_color=self.temp_accent_color)
        self._active_service_popup = popup
        popup.closed.connect(lambda t=tile: setattr(t, "_last_popup_close_time", time.monotonic()))
        if global_pos is not None:
            pos = QPoint(global_pos.x() + 4, global_pos.y() + 4)
        else:
            pos = tile.mapToGlobal(QPoint(0, tile.height() + 4))
        win_rect = self.frameGeometry()
        screen = tile.screen()
        avail = screen.availableGeometry() if screen is not None else win_rect
        max_r = min(win_rect.right() - 8, avail.right() - 6)
        min_l = max(win_rect.left() + 8, avail.left() + 6)
        max_b = min(win_rect.bottom() - 8, avail.bottom() - 6)
        min_t = max(win_rect.top() + 34, avail.top() + 6)
        if pos.x() + popup.width() > max_r:
            alt_x = (global_pos.x() - popup.width() - 4) if global_pos is not None else (max_r - popup.width())
            pos.setX(max(min_l, min(alt_x, max_r - popup.width())))
        if pos.y() + popup.height() > max_b:
            alt_y = (global_pos.y() - popup.height() - 4) if global_pos is not None else (tile.mapToGlobal(QPoint(0, -popup.height() - 4)).y())
            pos.setY(max(min_t, min(alt_y, max_b - popup.height())))
        popup.move(pos)
        popup.show()

    def _toggle_discord_udp_quick(self):
        new_val = not bool(self.game_filter_var.get())
        self.game_filter_var.set(new_val)
        self.config["game_filter"] = new_val
        self.save_config()
        self.log(f"Голосовой UDP-фильтр Discord: {'включен' if new_val else 'выключен'}")
        if self.winws_running:
            self.winws_restart_needed = True
            self._last_ui_states = None
            self.update_ui()

    def _ping_color(self, ms):
        if ms < 140:
            return "#2eb82e"
        if ms < 280:
            return "#f1c40f"
        return "#f97316"

    def _measure_url_ping_ipv4(self, url, timeout=2.5):
        import socket
        import ssl
        from urllib.parse import urlparse
        parsed = urlparse(url)
        host = parsed.hostname
        if not host:
            return False, 0
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        if host == "www.youtube.com" and path == "/":
            path = "/generate_204"
        try:
            infos = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
            ips = list(dict.fromkeys(r[4][0] for r in infos))
        except Exception:
            return False, 0
        if not ips:
            return False, 0

        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0\r\nAccept: */*\r\nConnection: close\r\n\r\n".encode("ascii", errors="ignore")

        for ip in ips[:3]:
            sk = None
            try:
                sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sk.settimeout(timeout)
                t0 = time.perf_counter()
                sk.connect((ip, 443))
                t_tcp = (time.perf_counter() - t0) * 1000
                tls_sk = ctx.wrap_socket(sk, server_hostname=host)
                t_tls = (time.perf_counter() - t0) * 1000
                tls_sk.sendall(req)
                data = tls_sk.recv(256)
                try:
                    tls_sk.close()
                except Exception:
                    pass
                if data:
                    rtt = t_tcp if t_tcp >= 8.0 else max(1.0, t_tls / 2.0)
                    return True, max(1, int(round(rtt)))
            except Exception:
                if sk is not None:
                    try:
                        sk.close()
                    except Exception:
                        pass
        return False, 0

    def probe_single_service(self, sdef):
        sid = sdef["id"]
        tile = self.service_tiles.get(sid)
        if not tile:
            return
        tile.set_probe_status("Проверка...", None)

        def _worker():
            urls = sdef.get("probe_urls") or [sdef["url"]]
            ok_cnt = 0
            best_ms = None
            for u in urls:
                ok, ms = self._measure_url_ping_ipv4(u, timeout=2.5)
                if ok:
                    ok_cnt += 1
                    if best_ms is None or ms < best_ms:
                        best_ms = ms
            if ok_cnt == len(urls):
                col = self._ping_color(best_ms)
                txt, ok = f"{best_ms} ms", True
                self.after(0, lambda n=sdef["title"], m=best_ms: self.log(f"Проверка {n}: доступен ({m} ms)", tag="success"))
            elif ok_cnt > 0:
                col = "#f1c40f"
                txt, ok = f"{ok_cnt}/{len(urls)} ({best_ms} ms)", None
                self.after(0, lambda n=sdef["title"], o=ok_cnt, tot=len(urls): self.log(f"Проверка {n}: частично ({o}/{tot})", tag="warn"))
            else:
                col = "#ff4b4b"
                txt, ok = "Недоступен", False
                self.after(0, lambda n=sdef["title"]: self.log(f"Проверка {n}: недоступен", tag="error"))
            self.after(0, lambda s=sid, tx=txt, o=ok, c=col: self.service_tiles[s].set_probe_status(tx, o, c) if s in self.service_tiles else None)

        threading.Thread(target=_worker, daemon=True).start()

    def quick_tune_service(self, sdef, on_progress=None, on_done=None):
        if self.is_testing:
            self.log("Тестирование уже запущено", tag="warn")
            return
        sid = sdef["id"]
        tile = self.service_tiles.get(sid)
        urls = list(sdef.get("probe_urls") or [sdef["url"]])
        if not urls or not self.methods:
            return

        def _worker():
            import requests
            import urllib3
            import concurrent.futures
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

            self.is_testing = True
            self.cancel_testing = False
            self.after(0, lambda: (
                self.btn_tune.configure(state="disabled", text="Подбор...", text_color_disabled="#555555"),
                self.btn_random.configure(state="disabled", text_color_disabled="#555555"),
                self.method_menu.configure(state="disabled"),
                tile.set_probe_status("Подбор...", None) if tile else None,
                self.update_ui(),
                self.log(f"=== БЫСТРЫЙ ПОДБОР ПОД {sdef['title'].upper()} ===")
            ))
            self.manage_hosts(True)
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0", "Connection": "close"}

            def _check(u):
                t0 = time.perf_counter()
                try:
                    with requests.Session() as s:
                        s.headers.update(headers)
                        r = s.get(u, timeout=(2.0, 2.5), verify=False, stream=True)
                        for ch in r.iter_content(chunk_size=16384):
                            if ch:
                                break
                        r.close()
                        return True, int((time.perf_counter() - t0) * 1000)
                except Exception:
                    return False, 0

            results = []
            self.stop_winws_service()
            exe_full = os.path.join(bin_path, "winws.exe")
            methods_list = list(self.methods.items())
            for idx, (m_name, m_args) in enumerate(methods_list):
                if self.cancel_testing or not self._alive:
                    break
                cur_i = idx + 1
                tot_n = len(methods_list)
                self.after(0, lambda i=cur_i, tot=tot_n, mn=m_name, t=tile: (
                    t.set_probe_status(f"Тест {i}/{tot}", None) if t else None,
                    on_progress(i, tot, mn) if on_progress else None,
                    self.log(f"Тест [{i}/{tot}]: {mn}...")
                ))
                subprocess.run(["taskkill", "/F", "/IM", "winws.exe"], capture_output=True, creationflags=0x08000000)
                time.sleep(0.08)
                raw = m_args.replace("%CUSTOM_PARAMS%", "").replace("%BIN%", bin_path + os.sep).replace("%LISTS%", lists_path + os.sep).replace("%GameFilter%", self.get_game_filter())
                proc = None
                try:
                    proc = subprocess.Popen(
                        f'"{exe_full}" {raw}', shell=False, creationflags=0x08000000, cwd=bin_path,
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                    time.sleep(0.42)
                    if proc.poll() is not None:
                        continue
                    ok_cnt = 0
                    sum_ms = 0
                    with concurrent.futures.ThreadPoolExecutor(max_workers=len(urls)) as ex:
                        for ok, ms in ex.map(_check, urls):
                            if ok:
                                ok_cnt += 1
                                sum_ms += ms
                    if ok_cnt > 0:
                        avg_ms = sum_ms // ok_cnt
                        results.append((ok_cnt, -avg_ms, m_name, avg_ms))
                        self.after(0, lambda mn=m_name, o=ok_cnt, tu=len(urls), ms=avg_ms: self.log(f"  {mn}: {o}/{tu} ({ms} ms)", tag="success"))
                        if ok_cnt == len(urls) and avg_ms < 450:
                            self.after(0, lambda mn=m_name, ms=avg_ms, n=sdef["title"]: self.log(f"Найден быстрый метод под {n}: {mn} ({ms} ms)", tag="success"))
                            break
                except Exception:
                    pass
                finally:
                    if proc is not None:
                        try:
                            proc.kill()
                            proc.wait(timeout=0.4)
                        except Exception:
                            pass

            self.stop_winws_service()
            self._stopping_winws = False
            self.winws_running = False
            self.is_testing = False
            self.manage_hosts(False)
            self.force_proc_scan = True

            if self.cancel_testing:
                self.after(300, lambda: setattr(self, "cancel_testing", False))
            elif results:
                results.sort(reverse=True)
                ok_cnt, _, best_name, best_ms = results[0]
                best_idx = list(self.methods.keys()).index(best_name) if best_name in self.methods else 0
                self.config["last_method_idx"] = best_idx

                def _apply():
                    self.method_var.set(best_name)
                    self.save_config()
                    if tile:
                        tile.set_probe_status(f"{best_ms} ms" if ok_cnt == len(urls) else f"{ok_cnt}/{len(urls)}", ok_cnt == len(urls))
                    self.log(f"Лучший метод для {sdef['title']}: {best_name} ({ok_cnt}/{len(urls)}, {best_ms} ms)", tag="success")
                    self.btn_tune.configure(state="normal", text="Авто-подбор")
                    self.btn_random.configure(state="normal")
                    self.method_menu.configure(state="normal")
                    self._last_ui_states = None
                    self.toggle_winws(force_start=True)
                    if on_done:
                        on_done(best_name, best_ms)

                self.after(0, _apply)
                return
            else:
                self.after(0, lambda: (
                    tile.set_probe_status("Недоступен", False) if tile else None,
                    self.log(f"Не удалось подобрать метод под {sdef['title']}", tag="error"),
                    on_done(None, 0) if on_done else None
                ))

            def _restore():
                self.btn_tune.configure(state="normal", text="Авто-подбор")
                self.btn_random.configure(state="normal")
                self.method_menu.configure(state="normal")
                self._last_ui_states = None
                self.update_ui()

            self.after(0, _restore)

        threading.Thread(target=_worker, daemon=True).start()

    def toggle_service_tile(self, sid):
        if sid == "telegram":
            self.toggle_tg()
            return
        tile = self.service_tiles.get(sid)
        if not tile:
            return
        new_state = not tile.is_service_enabled()
        tile.set_service_enabled(new_state)
        disabled = set(self.config.get("disabled_services", []))
        if new_state:
            disabled.discard(sid)
        else:
            disabled.add(sid)
        self.config["disabled_services"] = sorted(disabled)
        self.save_config()
        self._sync_service_excludes()
        self._update_services_counter()
        s_title = next((d["title"] for d in self._service_defs if d["id"] == sid), sid)
        self.log(f"Сервис {s_title}: {'включен в обход' if new_state else 'добавлен в исключения'}")
        if self.winws_running:
            self.winws_restart_needed = True
            self._last_ui_states = None
            self.update_ui()

    def _sync_service_excludes(self):
        start_m = "# --- WGo SERVICES EXCLUDE START ---"
        end_m = "# --- WGo SERVICES EXCLUDE END ---"
        excl_path = os.path.join(lists_path, "list-exclude.txt")
        disabled = set(self.config.get("disabled_services", []))
        excl_domains = []
        for sdef in self._service_defs:
            if sdef["id"] in disabled and sdef["domains"]:
                excl_domains.extend(sdef["domains"])
        try:
            os.makedirs(lists_path, exist_ok=True)
            lines = []
            if os.path.exists(excl_path):
                with open(excl_path, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.read().splitlines()
            cleaned = []
            in_blk = False
            for ln in lines:
                st = ln.strip()
                if st == start_m:
                    in_blk = True
                    continue
                if in_blk:
                    if st == end_m:
                        in_blk = False
                    continue
                cleaned.append(ln)
            while cleaned and not cleaned[-1].strip():
                cleaned.pop()
            if excl_domains:
                if cleaned:
                    cleaned.append("")
                cleaned.append(start_m)
                cleaned.extend(excl_domains)
                cleaned.append(end_m)
            with open(excl_path, "w", encoding="utf-8") as f:
                f.write("\n".join(cleaned) + ("\n" if cleaned else ""))
        except Exception as e:
            self.log(f"Ошибка обновления исключений: {e}", tag="error")

    def probe_all_services(self):
        if getattr(self, "_probing_services", False):
            return
        self._probing_services = True
        self.btn_probe_services.configure(state="disabled", text="Проверка...")
        all_defs = self._all_service_defs()
        for sdef in all_defs:
            t = self.service_tiles.get(sdef["id"])
            if t and (t.is_service_enabled() or sdef["id"] == "telegram"):
                t.set_probe_status("Проверка...", None)

        def _worker():
            import concurrent.futures

            def _check_one(sdef):
                sid = sdef["id"]
                t = self.service_tiles.get(sid)
                if not t or (not t.is_service_enabled() and sid != "telegram"):
                    return sid, "", None, None
                if sid == "telegram":
                    if self.tg_running:
                        txt = self.tg_ping_label.text()
                        if "ms" in txt and "--" not in txt:
                            return sid, txt, True, "#00d4ff"
                        return sid, "В сети", True, "#00d4ff"
                    return sid, "Оффлайн", None, "#666670"
                ok, ms = self._measure_url_ping_ipv4(sdef["url"], timeout=2.5)
                if ok:
                    return sid, f"{ms} ms", True, self._ping_color(ms)
                return sid, "Недоступен", False, "#ff4b4b"

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, max(1, len(all_defs)))) as ex:
                for sid, txt, ok, col in ex.map(_check_one, all_defs):
                    self.after(0, lambda s=sid, tx=txt, o=ok, c=col: self.service_tiles[s].set_probe_status(tx, o, c) if s in self.service_tiles else None)

            def _done():
                self._probing_services = False
                self.btn_probe_services.configure(state="normal", text="Проверить доступность")
            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def share_current_method(self):
        from bin.wgo.method_engine import encode_method_code
        m_name = self.method_var.get()
        m_args = self.methods.get(m_name, "")
        if not m_args:
            self.log("Нет выбранного метода для экспорта", tag="error")
            return
        try:
            code = encode_method_code(m_name, m_args)
        except Exception as e:
            self.log(f"Ошибка экспорта метода: {e}", tag="error")
            return
        QApplication.clipboard().setText(code)
        self.log(f"Код метода «{m_name}» скопирован ({len(code)} симв.)")
        self.btn_share_method.configure(text="Скопирован!")
        QTimer.singleShot(1400, lambda: self.btn_share_method.configure(text="Поделиться") if self._alive else None)

    def switch_page(self, idx):
        if idx == self._current_page_idx:
            return
        if self._current_page_idx == 6 and idx != 6 and self.settings_window is not None:
            self._revert_unsaved_theme()
        if idx == 1:
            self._refresh_custom_methods_list()
        elif idx == 2:
            self._sites_loaded = True
            self._refresh_sites_list()
        elif idx == 3:
            self._refresh_tracker_apps()
        elif idx == 5:
            self.open_credits()
        elif idx == 6:
            self.open_settings()
        self._current_page_idx = idx
        self.main_stack.slide_to(idx)
        if getattr(self, "_toast_visible", False) and hasattr(self, "update_toast"):
            self.update_toast.raise_()
        if hasattr(self, "snow_overlay") and self.snow_overlay and self.snow_overlay.isVisible():
            self.snow_overlay.raise_()
        for k, btn in self.nav_buttons.items():
            btn.set_active(k == idx)

    def _set_update_btn_visible(self, visible):
        if not visible:
            self._animate_update_toast(False)

    def copy_logs(self):
        QApplication.clipboard().setText(self.log_box.toPlainText())
        self.log("Логи скопированы в буфер обмена")

    def clear_logs(self):
        self._log_entries.clear()
        self.log_box.clear()
        self.log("История событий очищена")

    def open_credits(self):
        if self.credits_frame is not None:
            self.credits_slot_lay.removeWidget(self.credits_frame)
            self.credits_frame.hide()
            self.credits_frame.setParent(None)
            self.credits_frame.deleteLater()
            self.credits_frame = None

        self.credits_frame = RoundedFrame(self, self.credits_slot, fg_color="transparent", corner_radius=0)
        c_lay = QVBoxLayout(self.credits_frame)
        c_lay.setContentsMargins(22, 18, 22, 18)
        c_lay.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        self.credits_title = ThemedLabel(
            self, "WGo Team", self.credits_frame,
            font_spec=("Orbitron", 22, "bold"), text_color=self.temp_accent_color
        )
        hdr.addWidget(self.credits_title)
        hdr.addStretch(1)
        c_lay.addLayout(hdr)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        hero = CreditsCard(self, accent_color="#38bdf8", corner_radius=16, parent=self.credits_frame)
        h_lay = QHBoxLayout(hero)
        h_lay.setContentsMargins(16, 14, 16, 14)
        h_lay.setSpacing(14)
        h_lay.addWidget(BadgeAvatar(self, icon="code", accent_color="#38bdf8", size=44, parent=hero), 0, Qt.AlignmentFlag.AlignTop)

        a_col = QVBoxLayout()
        a_col.setSpacing(6)
        a_top = QHBoxLayout()
        a_top.addWidget(ThemedLabel(self, "Windows220_22", hero, font_spec=("Segoe UI", 16, "bold"), text_color=("#09090b", "#ffffff")))
        a_top.addStretch()
        a_top.addWidget(ThemedLabel(
            self, "Автор", hero, font_spec=("Segoe UI", 11, "bold"),
            fg_color=("#e0f2fe", "#142c3d"), text_color=("#0369a1", "#7dd3fc"),
            corner_radius=6, pad_x=10, pad_y=3, align=Qt.AlignmentFlag.AlignCenter
        ))
        a_col.addLayout(a_top)
        a_col.addWidget(ThemedLabel(
            self, "Создатель и разработчик WGo. Пишет код, переписывает все с нуля и развивает проект вместе с главным напарником.", hero,
            font_spec=("Segoe UI", 12), text_color=("#3f3f46", "#c4c4cc"), wrap=True
        ))
        a_col.addStretch(1)
        h_lay.addLayout(a_col, 1)
        top_row.addWidget(hero, 1)

        qa_card = CreditsCard(self, accent_color="#f43f5e", corner_radius=16, parent=self.credits_frame)
        q_lay = QHBoxLayout(qa_card)
        q_lay.setContentsMargins(16, 14, 16, 14)
        q_lay.setSpacing(14)
        q_lay.addWidget(BadgeAvatar(self, icon="megaphone", accent_color="#fb7185", size=44, parent=qa_card), 0, Qt.AlignmentFlag.AlignTop)

        q_col = QVBoxLayout()
        q_col.setSpacing(6)
        q_top = QHBoxLayout()
        q_top.addWidget(ThemedLabel(self, "ZAHSMI", qa_card, font_spec=("Segoe UI", 16, "bold"), text_color=("#09090b", "#ffffff")))
        q_top.addStretch()
        q_top.addWidget(ThemedLabel(
            self, "Пиар и тесты", qa_card, font_spec=("Segoe UI", 11, "bold"),
            fg_color=("#ffe4e6", "#381522"), text_color=("#be123c", "#fda4af"),
            corner_radius=6, pad_x=10, pad_y=3, align=Qt.AlignmentFlag.AlignCenter
        ))
        q_col.addLayout(q_top)
        q_col.addWidget(ThemedLabel(
            self, "Лучший друг и правая рука автора. Первым проверяет обновления на баги и помогает с продвижением WGo.", qa_card,
            font_spec=("Segoe UI", 12), text_color=("#3f3f46", "#c4c4cc"), wrap=True
        ))
        q_col.addStretch(1)
        q_lay.addLayout(q_col, 1)
        top_row.addWidget(qa_card, 1)
        c_lay.addLayout(top_row)

        design_row = QHBoxLayout()
        design_row.setSpacing(12)
        for d_name, d_tag, d_desc, d_col, d_txt_l, d_txt_d, d_bg_l, d_bg_d in [
            ("!🐞»₊°𝙎𝙥𝙞𝙧𝙩🦅", "v1.5.0+", "Новая аватарка WGo", "#a855f7", "#7e22ce", "#e9d5ff", "#f3e8ff", "#2a173d"),
            ("Arsen4ic", "до v1.5.0", "Старая аватарка WGo", "#f59e0b", "#b45309", "#fde68a", "#fef3c7", "#33220c")
        ]:
            d_tile = CreditsCard(self, accent_color=d_col, corner_radius=16, parent=self.credits_frame)
            dl = QHBoxLayout(d_tile)
            dl.setContentsMargins(16, 12, 16, 12)
            dl.setSpacing(12)
            dl.addWidget(BadgeAvatar(self, icon="pen", accent_color=d_col, size=38, parent=d_tile))
            d_info = QVBoxLayout()
            d_info.setSpacing(3)
            dt_top = QHBoxLayout()
            dt_top.addWidget(ThemedLabel(self, d_name, d_tile, font_spec=("Segoe UI", 15, "bold"), text_color=("#09090b", "#ffffff")))
            dt_top.addStretch()
            dt_top.addWidget(ThemedLabel(
                self, f"Дизайн · {d_tag}", d_tile, font_spec=("Segoe UI", 11, "bold"),
                fg_color=(d_bg_l, d_bg_d), text_color=(d_txt_l, d_txt_d),
                corner_radius=6, pad_x=8, pad_y=3, align=Qt.AlignmentFlag.AlignCenter
            ))
            d_info.addLayout(dt_top)
            d_info.addWidget(ThemedLabel(self, d_desc, d_tile, font_spec=("Segoe UI", 12), text_color=("#3f3f46", "#b4b4be")))
            dl.addLayout(d_info, 1)
            design_row.addWidget(d_tile, 1)
        c_lay.addLayout(design_row)

        vip_card = CreditsCard(self, accent_color="#eab308", is_vip=True, corner_radius=16, parent=self.credits_frame)
        vl = QVBoxLayout(vip_card)
        vl.setContentsMargins(18, 16, 18, 16)
        vl.setSpacing(14)

        v_top = QHBoxLayout()
        v_top.setSpacing(14)
        v_top.addWidget(BadgeAvatar(self, icon="crown", accent_color="#facc15", size=42, parent=vip_card))

        vt_col = QVBoxLayout()
        vt_col.setSpacing(2)
        vt_col.addWidget(ThemedLabel(self, "Вы — главная часть WGo", vip_card, font_spec=("Segoe UI", 16, "bold"), text_color=("#854d0e", "#fef08a")))
        vt_col.addWidget(ThemedLabel(self, "Спасибо, что пользуетесь программой!", vip_card, font_spec=("Segoe UI", 12), text_color=("#52525b", "#d4d4d8")))
        v_top.addLayout(vt_col, 1)
        vl.addLayout(v_top)

        launches = self.stats.get("app_launches", 1)
        mins = self.stats.get("total_work_time", 0)
        hours = mins // 60
        rem_m = mins % 60
        time_val = f"{hours}ч {rem_m}м" if hours > 0 else f"{rem_m} мин"
        first_run = self.stats.get("first_run_date", "—")

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)
        for m_val, m_lbl in [
            (time_val, "Время в WGo"),
            (str(launches), "Запусков WGo"),
            (first_run, "Первый запуск")
        ]:
            m_box = RoundedFrame(self, vip_card, fg_color=("#fef9c3", "#1d180b"), border_color=("#e6cc6e", "#3d3112"), border_width=1, corner_radius=12)
            ml = QVBoxLayout(m_box)
            ml.setContentsMargins(12, 12, 12, 12)
            ml.setSpacing(3)
            ml.addWidget(ThemedLabel(self, m_val, m_box, font_spec=("Segoe UI", 18, "bold"), text_color=("#713f12", "#ffffff"), align=Qt.AlignmentFlag.AlignCenter))
            ml.addWidget(ThemedLabel(self, m_lbl, m_box, font_spec=("Segoe UI", 11, "bold"), text_color=("#854d0e", "#d4c38a"), align=Qt.AlignmentFlag.AlignCenter))
            metrics_row.addWidget(m_box, 1)
        vl.addLayout(metrics_row)

        vl.addWidget(ThemedLabel(
            self,
            "Цифры не совсем точные — статистика ведётся не так давно, а часть данных могла сбиться из-за прошлых багов.",
            vip_card, font_spec=("Segoe UI", 11), text_color=("#71717a", "#9ca3af"), wrap=True
        ))
        c_lay.addWidget(vip_card)
        c_lay.addStretch(1)

        bottom_bar = RoundedFrame(self, self.credits_frame, fg_color=("#e9e9ed", "#0c0c0e"), border_color=("#d4d4dc", "#1c1c21"), border_width=1, corner_radius=16)
        bb_lay = QHBoxLayout(bottom_bar)
        bb_lay.setContentsMargins(18, 12, 14, 12)
        bb_lay.setSpacing(12)

        fb_col = QVBoxLayout()
        fb_col.setSpacing(2)
        fb_col.addWidget(ThemedLabel(self, "Нашли баг или есть идея?", bottom_bar, font_spec=("Segoe UI", 14, "bold"), text_color=("#09090b", "#ffffff")))
        fb_col.addWidget(ThemedLabel(self, "Напишите нам через форму обратной связи", bottom_bar, font_spec=("Segoe UI", 12), text_color=("#52525b", "#a1a1aa")))
        bb_lay.addLayout(fb_col, 1)

        self.feedback_btn = StyledButton(
            self, text="Написать",
            command=lambda: _open_url("https://forms.gle/L83YrgySsnyfGUq68"),
            parent=bottom_bar, fg_color="transparent", hover_color=("#e6e6ec", "#1a1a22"),
            border_width=2, border_color=self.temp_accent_color,
            text_color=("#18181b", self.temp_accent_color), font_spec=("Segoe UI", 13, "bold"),
            width=120, height=36, corner_radius=10
        )
        bb_lay.addWidget(self.feedback_btn)
        c_lay.addWidget(bottom_bar)

        self.credits_slot_lay.addWidget(self.credits_frame)

    def auto_tune_methods(self):
        def tuning_process():
            import socket
            import urllib3
            import requests
            import concurrent.futures
            from urllib.parse import urlparse
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

            self.is_testing = True
            self.cancel_testing = False
            self.after(0, lambda: (
                self.btn_tune.configure(state="disabled", text="Тестирование...", text_color_disabled="#555555"),
                self.btn_random.configure(state="disabled", text_color_disabled="#555555"),
                self.method_menu.configure(state="disabled"),
                self.update_ui()
            ))

            methods_list = list(self.methods.items())
            total = len(methods_list)

            domains = []
            for lst in ["list-ping.txt"]:
                p = os.path.join(lists_path, lst)
                if os.path.exists(p):
                    try:
                        with open(p, "r", encoding="utf-8") as f:
                            for line in f:
                                d = line.strip()
                                if d and not d.startswith("#"):
                                    if not d.startswith("http"):
                                        d = "https://" + d
                                    domains.append(d)
                    except Exception:
                        pass

            if "https://gateway.discord.gg" not in domains:
                domains.append("https://gateway.discord.gg")
            domains = list(dict.fromkeys(domains))
            total_domains = len(domains)

            if total_domains == 0:
                self.after(0, lambda: self.log("ОШИБКА: Нет доменов для проверки"))
                self.is_testing = False
                self.after(0, lambda: (
                    self.btn_tune.configure(state="normal", text="Авто-подбор"),
                    self.btn_random.configure(state="normal"),
                    self.method_menu.configure(state="normal"),
                    self.update_ui()
                ))
                return

            self.after(0, lambda: self.log("=== ЗАПУСК АВТОПОДБОРА ==="))
            self.after(0, lambda: self.log(f"Найдено доменов для проверки: {total_domains}"))
            self.manage_hosts(True)

            orig_getaddrinfo = socket.getaddrinfo
            dns_cache = {}

            def probe_tcp(ip):
                t0 = time.perf_counter()
                sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sk.settimeout(1.2)
                try:
                    sk.connect((ip, 443))
                    return 0, int((time.perf_counter() - t0) * 1000)
                except Exception:
                    return 1, 9999
                finally:
                    try:
                        sk.close()
                    except Exception:
                        pass

            resolved_hosts = {}

            def resolve_one(url):
                host = urlparse(url).hostname
                if not host:
                    return None, []
                try:
                    res = orig_getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
                    return host, list(dict.fromkeys(r[4][0] for r in res))
                except Exception:
                    return host, []

            with concurrent.futures.ThreadPoolExecutor(max_workers=24) as w_ex:
                for host, ips in w_ex.map(resolve_one, domains):
                    if host and ips:
                        resolved_hosts[host] = ips

            uniq_ips = []
            for ips in resolved_hosts.values():
                if len(ips) > 1:
                    for ip in ips[:5]:
                        if ip not in uniq_ips:
                            uniq_ips.append(ip)

            ip_rank = {}

            def probe_uniq(ip):
                st = probe_tcp(ip)
                if st[0] != 0:
                    st = probe_tcp(ip)
                return ip, st

            if uniq_ips:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(24, len(uniq_ips))) as p_ex:
                    for ip, st in p_ex.map(probe_uniq, uniq_ips):
                        ip_rank[ip] = st

            for host, ips in resolved_hosts.items():
                if len(ips) > 1:
                    ranked = sorted(((ip_rank.get(ip, (1, 9999)), ip) for ip in ips[:5]), key=lambda x: x[0])
                    good = [ip for (fl, _), ip in ranked if fl == 0]
                    ips = good + [ip for ip in ips if ip not in good]
                dns_cache[host] = ips[:4]

            def cached_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
                if isinstance(host, str) and host in dns_cache:
                    out = []
                    for ip in dns_cache[host]:
                        out.extend(orig_getaddrinfo(ip, port, socket.AF_INET, type, proto, flags))
                    if out:
                        return out
                return orig_getaddrinfo(host, port, family, type, proto, flags)

            results_data = []

            def get_system_user_agent():
                try:
                    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")
                    for i in range(0, winreg.QueryInfoKey(key)[0]):
                        skey_name = winreg.EnumKey(key, i)
                        skey = winreg.OpenKey(key, skey_name)
                        try:
                            name = winreg.QueryValueEx(skey, "DisplayName")[0]
                            if "Chrome" in name or "Edge" in name or "Yandex" in name:
                                ver = winreg.QueryValueEx(skey, "DisplayVersion")[0]
                                return f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver} Safari/537.36"
                        except Exception:
                            pass
                except Exception:
                    pass
                return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

            headers = {
                "User-Agent": get_system_user_agent(),
                "Connection": "close",
                "Cache-Control": "no-cache"
            }

            heavy_hosts = ("www.youtube.com", "i.ytimg.com", "discord.com", "assetdelivery.roblox.com")

            def check_url(url):
                if self.cancel_testing:
                    return False, 0, url, "Отменено"
                need_bytes = 32768 if any(h in url for h in heavy_hosts) else 4096
                stripped = url.rstrip("/")
                if stripped == "https://i.ytimg.com":
                    req_url = "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg"
                elif stripped == "https://assetdelivery.roblox.com":
                    req_url = "https://assetdelivery.roblox.com/v1/asset/?id=1818"
                else:
                    req_url = url
                start_t = time.perf_counter()
                try:
                    with requests.Session() as s:
                        s.headers.update(headers)
                        is_gvideo = "googlevideo.com" in url
                        res = s.get(req_url, timeout=(2.4, 2.9), verify=False, allow_redirects=(is_gvideo or need_bytes > 4096), stream=True)
                        code = res.status_code
                        got = 0
                        for chunk in res.iter_content(chunk_size=16384):
                            if not chunk:
                                break
                            got += len(chunk)
                            if got >= need_bytes:
                                break
                        res.close()
                        return True, int((time.perf_counter() - start_t) * 1000), url, f"УСПЕХ (HTTP {code})"
                except requests.exceptions.ConnectTimeout:
                    return False, 0, url, "ConnectTimeout"
                except requests.exceptions.Timeout:
                    return False, 0, url, "Timeout"
                except requests.exceptions.ConnectionError:
                    return False, 0, url, "Connection Error (Сброс/Отказ)"
                except Exception as e:
                    return False, 0, url, f"Error: {type(e).__name__}"

            socket.getaddrinfo = cached_getaddrinfo
            try:
                self.stop_winws_service()
                exe_full = os.path.join(bin_path, "winws.exe")
                for i, (name, args) in enumerate(methods_list):
                    if self.cancel_testing:
                        self.after(0, lambda: self.log("ТЕСТИРОВАНИЕ ОСТАНОВЛЕНО ПОЛЬЗОВАТЕЛЕМ"))
                        break
                    self.after(0, lambda idx=i + 1, n=name: self.log(f"Тест [{idx}/{total}]: {n}"))
                    subprocess.run(["taskkill", "/F", "/IM", "winws.exe"], capture_output=True, creationflags=0x08000000)
                    time.sleep(0.1)
                    raw_args = args.replace("%CUSTOM_PARAMS%", "")
                    raw_args = raw_args.replace("%BIN%", bin_path + os.sep).replace("%LISTS%", lists_path + os.sep).replace("%GameFilter%", self.get_game_filter())
                    test_proc = None
                    try:
                        test_proc = subprocess.Popen(
                            f'"{exe_full}" {raw_args}',
                            shell=False,
                            creationflags=0x08000000,
                            cwd=bin_path,
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL
                        )
                        for _ in range(5):
                            if self.cancel_testing:
                                break
                            time.sleep(0.1)

                        if self.cancel_testing:
                            self.after(0, lambda: self.log("ТЕСТИРОВАНИЕ ОСТАНОВЛЕНО ПОЛЬЗОВАТЕЛЕМ"))
                            break

                        if test_proc.poll() is not None:
                            self.after(0, lambda n=name, rc=test_proc.returncode: self.log(f"  Сбой запуска {n} (код {rc})", tag="error"))
                            continue

                        ok_cnt = 0
                        t_ms = 0

                        executor = concurrent.futures.ThreadPoolExecutor(max_workers=24)
                        future_to_url = {executor.submit(check_url, url): url for url in domains}
                        try:
                            for future in concurrent.futures.as_completed(future_to_url, timeout=14.0):
                                if self.cancel_testing:
                                    break
                                try:
                                    success, ping_ms, url_tested, msg = future.result()
                                    if success:
                                        ok_cnt += 1
                                        t_ms += ping_ms
                                    else:
                                        print(f"[DEBUG] {name} | {url_tested} -> {msg}")
                                except Exception as e:
                                    print(f"[DEBUG] {name} | Ошибка будущего объекта: {e}")
                        except concurrent.futures.TimeoutError:
                            for f, u in future_to_url.items():
                                if not f.done():
                                    print(f"[DEBUG] {name} | {u} -> Timeout (Пул)")
                        finally:
                            executor.shutdown(wait=False, cancel_futures=True)

                        if self.cancel_testing:
                            self.after(0, lambda: self.log("ТЕСТИРОВАНИЕ ОСТАНОВЛЕНО ПОЛЬЗОВАТЕЛЕМ"))
                            break

                        avg_ping = int(t_ms / ok_cnt) if ok_cnt > 0 else 0
                        percent = (ok_cnt / total_domains) * 100 if total_domains > 0 else 0

                        self.after(0, lambda o=ok_cnt, p=percent, ap=avg_ping: self.log(f"  Результат: {o}/{total_domains} ({p:.1f}%) | Пинг: {ap}ms"))

                        if ok_cnt > 0:
                            results_data.append({"name": name, "score": percent, "ok": ok_cnt, "ping": avg_ping})
                    except Exception:
                        pass
                    finally:
                        if test_proc is not None:
                            try:
                                test_proc.kill()
                                test_proc.wait(timeout=0.5)
                            except Exception:
                                pass
            finally:
                socket.getaddrinfo = orig_getaddrinfo

            self.stop_winws_service()
            self._stopping_winws = False
            self.winws_running = False
            self.is_testing = False
            self.manage_hosts(False)
            self.force_proc_scan = True

            if getattr(self, "cancel_testing", False):
                self.after(300, lambda: setattr(self, "cancel_testing", False))
            elif results_data:
                ranked_res = sorted(results_data, key=lambda x: (x["score"], -x["ping"]), reverse=True)
                best = ranked_res[0]
                top_summary = ", ".join(f"{r['name']} ({r['score']:.1f}% / {r['ping']}ms)" for r in ranked_res[:3])
                self.after(0, lambda s=top_summary: self.log(f"ТОП-3: {s}"))
                best_idx = list(self.methods.keys()).index(best["name"]) if best["name"] in self.methods else 0
                self.config["last_method_idx"] = best_idx

                def apply_best():
                    self.method_var.set(best["name"])
                    self.save_config()
                    self.log(f"ВЫБРАН ЛУЧШИЙ МЕТОД: {best['name']} ({best['score']:.1f}% успеха)")
                    self.btn_tune.configure(state="normal", text="Авто-подбор")
                    self.btn_random.configure(state="normal")
                    self.method_menu.configure(state="normal")
                    self._last_ui_states = None
                    self.toggle_winws(force_start=True)

                self.after(0, apply_best)
                return
            else:
                self.after(0, lambda: self.log("ОШИБКА: Ни один метод не ответил успешно"))

            def restore_ui():
                self.btn_tune.configure(state="normal", text="Авто-подбор")
                self.btn_random.configure(state="normal")
                self.method_menu.configure(state="normal")
                self._last_ui_states = None
                self.update_ui()

            self.after(0, restore_ui)

        threading.Thread(target=tuning_process, daemon=True).start()

    def get_tg_port(self):
        try:
            return max(1, min(65535, int(self.config.get("tg_port", 1443))))
        except Exception:
            return 1443

    def restart_tg(self):
        self.tg_restart_needed = False
        if self.tg_proxy_active:
            self.toggle_tg()
        def _wait_and_start():
            old_t = getattr(self, "tg_thread", None)
            if old_t is not None and old_t.is_alive():
                old_t.join(timeout=2.5)
            self.after(0, lambda: self.toggle_tg() if not self.tg_proxy_active else None)
        threading.Thread(target=_wait_and_start, daemon=True).start()

    def is_port_busy(self, port=1080):
        try:
            for conn in psutil.net_connections(kind='tcp'):
                if conn.laddr.port == port and conn.status == 'LISTEN':
                    self.occupied_pid = conn.pid
                    return True
            self.occupied_pid = None
            return False
        except Exception:
            self.occupied_pid = None
            return False

    def create_tray_icon(self):
        if self.tray_icon:
            self.update_tray_menu()
            return
        import pystray
        from PIL import Image
        if self.icon_image is None:
            try:
                if os.path.exists(icon_path):
                    self.icon_image = Image.open(icon_path)
                else:
                    self.icon_image = Image.new("RGBA", (64, 64), (14, 165, 233, 255))
            except Exception:
                self.icon_image = Image.new("RGBA", (64, 64), (14, 165, 233, 255))
        self.tray_icon = pystray.Icon("WGo", self.icon_image, "WGo")
        self.update_tray_menu()
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def update_tray_menu(self):
        if not self.tray_icon or not self._alive:
            return
        import pystray
        from pystray import MenuItem as item

        has_link = bool(self._get_current_tg_link())
        if self.tg_running:
            if getattr(self, 'tg_restart_needed', False):
                tg_label = "↻ Перезапустить прокси"
                tg_action = lambda icon, it: self.after(0, self.restart_tg)
            else:
                tg_label = "● Остановить прокси"
                tg_action = lambda icon, it: self.after(0, self.toggle_tg)
            tg_enabled = True
            link_enabled = True
        elif self.port_occupied:
            tg_label = f"× Порт {self.get_tg_port()} занят (PID: {getattr(self, 'occupied_pid', '?')})"
            tg_action = None
            tg_enabled = False
            link_enabled = has_link
        else:
            tg_label = "○ Запустить прокси"
            tg_action = lambda icon, it: self.after(0, self.toggle_tg)
            tg_enabled = True
            link_enabled = has_link

        dpi_error = getattr(self, 'dpi_port_occupied', False)
        if self.is_testing:
            dpi_label = "Тестирование"
            dpi_action = None
            dpi_enabled = False
        elif getattr(self, '_winws_busy', False):
            dpi_label = "↻ Переключение обхода DPI..."
            dpi_action = None
            dpi_enabled = False
        elif self.winws_running:
            if getattr(self, 'winws_restart_needed', False):
                dpi_label = "↻ Перезапустить обход DPI"
                dpi_action = lambda icon, it: self.after(0, self.restart_winws)
            else:
                dpi_label = "● Остановить обход DPI"
                dpi_action = lambda icon, it: self.after(0, self.toggle_winws)
            dpi_enabled = True
        elif dpi_error:
            dpi_label = "× ОШИБКА"
            dpi_action = None
            dpi_enabled = False
        else:
            dpi_label = "○ Запустить обход DPI"
            dpi_action = lambda icon, it: self.after(0, self.toggle_winws)
            dpi_enabled = True

        try:
            methods_submenu = []
            cur_m = self.method_var.get()
            for m_name in self.builtin_methods.keys():
                label = f"● {m_name}" if m_name == cur_m else f"○ {m_name}"
                methods_submenu.append(item(label, self.make_method_setter(m_name)))
            custom_keys = [k for k in self.custom_methods.keys() if k not in self.builtin_methods]
            if custom_keys:
                if methods_submenu:
                    methods_submenu.append(pystray.Menu.SEPARATOR)
                for m_name in custom_keys:
                    label = f"● {m_name}" if m_name == cur_m else f"○ {m_name}"
                    methods_submenu.append(item(label, self.make_method_setter(m_name)))

            menu_items = [
                item('Развернуть WGo', lambda icon, it: self.after(0, self.show_window), default=True),
                pystray.Menu.SEPARATOR,
                item(tg_label, tg_action, enabled=tg_enabled),
                item('Подключить в Telegram', lambda icon, it: self.after(0, self.open_tg_link), enabled=link_enabled),
                pystray.Menu.SEPARATOR,
                item(dpi_label, dpi_action, enabled=dpi_enabled),
                item('Выбрать метод', pystray.Menu(*methods_submenu)),
                pystray.Menu.SEPARATOR,
                item('Выход', lambda icon, it: self.after(0, self.quit_app))
            ]

            self.tray_icon.menu = pystray.Menu(*menu_items)
            self.tray_icon.update_menu()
        except Exception:
            pass

    def update_ui(self):
        dpi_error = getattr(self, 'dpi_port_occupied', False)
        occ_pid = getattr(self, 'occupied_pid', None)
        is_canceling = getattr(self, 'cancel_testing', False)
        restart_needed = getattr(self, 'winws_restart_needed', False)
        tg_restart = getattr(self, 'tg_restart_needed', False)
        winws_busy = getattr(self, '_winws_busy', False)
        winws_busy_action = getattr(self, '_winws_busy_action', None)
        cur_tg_port = self.get_tg_port()
        current_states = (self.tg_running, self.winws_running, self.port_occupied, dpi_error, self.is_testing, is_canceling, occ_pid, restart_needed, tg_restart, cur_tg_port, winws_busy, winws_busy_action)
        last_states = getattr(self, '_last_ui_states', None)

        if current_states != last_states:
            self._last_ui_states = current_states

            def stop_tuning_action():
                self.cancel_testing = True
                self.is_testing = False
                self.winws_running = False
                self._last_ui_states = None
                self.update_ui()
                def _stop_bg():
                    try:
                        self.stop_winws_service()
                    finally:
                        self._stopping_winws = False
                threading.Thread(target=_stop_bg, daemon=True).start()

            if getattr(self, "cancel_testing", False):
                self.dpi_status_badge.configure(text="ТЕСТ", text_color="#f1c40f")
                self.btn_wgo.configure(text="ОСТАНОВКА...", border_color="#555555", text_color="#555555", state="disabled")
            elif self.is_testing:
                self.dpi_status_badge.configure(text="ТЕСТ", text_color="#f1c40f")
                self.btn_wgo.configure(text="ОСТАНОВИТЬ", border_color="#f1c40f", text_color="#f1c40f", state="normal", hover_color=self.hover_yellow, command=stop_tuning_action)
            elif winws_busy:
                busy_txt = "ЗАПУСК..." if winws_busy_action == "start" else "ОСТАНОВКА..."
                self.btn_wgo.configure(text=busy_txt, border_color="#555555", text_color="#555555", state="disabled")
            elif self.winws_running:
                if restart_needed:
                    self.dpi_status_badge.configure(text="В СЕТИ", text_color="#23c91d")
                    self.btn_wgo.configure(text="ПЕРЕЗАПУСТИТЬ", border_color="#f1c40f", text_color="#f1c40f", state="normal", hover_color=self.hover_yellow, command=self.restart_winws)
                else:
                    self.dpi_status_badge.configure(text="В СЕТИ", text_color="#23c91d")
                    self.btn_wgo.configure(text="ОСТАНОВИТЬ", border_color="#ff4b4b", text_color="#ff4b4b", state="normal", hover_color=self.hover_red, command=self.toggle_winws)
            elif dpi_error:
                self.dpi_status_badge.configure(text="ОШИБКА", text_color="#f1c40f")
                self.btn_wgo.configure(text="НЕИЗВЕСТНО", border_color="#555555", text_color="#555555", state="disabled")
            else:
                self.dpi_status_badge.configure(text="ОФФЛАЙН", text_color="#ff4b4b")
                self.btn_wgo.configure(text="ЗАПУСТИТЬ", border_color="#2eb82e", text_color="#2eb82e", state="normal", hover_color=self.hover_green, command=self.toggle_winws)

            if self.tg_running:
                self.tg_status_badge.configure(text="В СЕТИ", text_color="#00d4ff")
                if tg_restart:
                    self.btn_tg.configure(text="ПЕРЕЗАПУСТИТЬ", border_color="#f1c40f", text_color="#f1c40f", state="normal", hover_color=self.hover_yellow, command=self.restart_tg)
                else:
                    self.btn_tg.configure(text="ОСТАНОВИТЬ", border_color="#ff4b4b", text_color="#ff4b4b", state="normal", hover_color=self.hover_red, command=self.toggle_tg)
            elif self.port_occupied:
                self.tg_status_badge.configure(text="ОШИБКА", text_color="#f1c40f")
                pid_info = f"ПОРТ {cur_tg_port} ЗАНЯТ (PID: {occ_pid if occ_pid else '?'})"
                self.btn_tg.configure(text=pid_info, border_color="#555555", text_color="#555555", state="disabled")
            else:
                self.tg_status_badge.configure(text="ОФФЛАЙН", text_color="#ff4b4b")
                self.btn_tg.configure(text="ЗАПУСТИТЬ", border_color="#00d4ff", text_color="#00d4ff", state="normal", hover_color=self.hover_blue, command=self.toggle_tg)

            self._refresh_tg_link_display()
            if hasattr(self, "service_tiles") and "telegram" in self.service_tiles:
                self.service_tiles["telegram"].set_service_enabled(self.tg_running)
                self._update_services_counter()
            if hasattr(self, "logo_widget") and self.logo_widget:
                self.logo_widget.set_status(self.winws_running, self.tg_running)
            self.update_border_color()

            if self.tray_icon:
                self.last_tg_status = self.tg_running
                self.last_winws_status = self.winws_running
                self.last_port_status = self.port_occupied
                self.last_dpi_port_status = dpi_error
                self.update_tray_menu()

    def make_method_setter(self, method_name):
        def set_method(icon=None, item=None):
            def _apply():
                self.method_var.set(method_name)
                self.on_method_change(method_name)
                self.update_tray_menu()
            self.after(0, _apply)
        return set_method

    def withdraw_to_tray(self, event=None, force=False):
        if force or self._win_action_from_ru.get(self.minimize_action_var.get(), "tray") == "tray":
            if self.whats_new_win is not None:
                try:
                    self.whats_new_win.close()
                except Exception:
                    pass
                self.whats_new_win = None
            self.hide()
            if not self.tray_icon:
                self.create_tray_icon()

    def instance_listener(self):
        if not _show_event:
            return
        k32 = ctypes.WinDLL('kernel32')
        k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        k32.WaitForSingleObject.restype = ctypes.c_uint
        while self._alive:
            if k32.WaitForSingleObject(_show_event, 500) == 0:
                self.show_window()

    def show_window(self, icon=None, item=None):
        def _restore():
            if self.tray_icon:
                ti = self.tray_icon
                self.tray_icon = None
                try:
                    ti.stop()
                except Exception:
                    pass
            self.showNormal()
            self.raise_()
            self.activateWindow()
            apply_dwm_titlebar_theme(self, self.is_dark())

        self.after(0, _restore)

    def track_work_time(self):
        try:
            self.stats["total_work_time"] += 1
            save_stats(self.stats)
        except Exception:
            pass
        finally:
            if self._alive:
                self.after(60000, self.track_work_time)

    def quit_app(self, icon=None, item=None):
        self._alive = False
        self._stop_app_tracker()
        gen = getattr(self, "_strategy_gen", None)
        if gen is not None:
            try:
                gen.stop()
            except Exception:
                pass
        if self.tray_icon:
            ti = self.tray_icon
            self.tray_icon = None
            try:
                ti.stop()
            except Exception:
                pass
        if self.tg_proxy_active and hasattr(self, 'proxy_stop_event'):
            try:
                self.proxy_stop_event.set()
            except Exception:
                pass
        was_winws = self.winws_running
        if self.close_services_on_exit_var.get() or not was_winws:
            self.stop_winws_service()
            if was_winws:
                self.manage_hosts(False)
        try:
            current_pid = os.getpid()
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    pinfo = proc.info
                    if pinfo['pid'] == current_pid:
                        continue
                    if pinfo['name'] == "python.exe" and pinfo['cmdline']:
                        cmd_line = " ".join(pinfo['cmdline']).lower()
                        if "tg_proxy" in cmd_line:
                            psutil.Process(pinfo['pid']).kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception:
            pass
        try:
            self.hide()
            QApplication.quit()
        except Exception:
            pass
        threading.Timer(0.1, lambda: os._exit(0)).start()

    def set_autostart(self, enabled):
        task_name = "WGo"
        if enabled:
            try:
                if getattr(sys, 'frozen', False):
                    tr_cmd = f'"{sys.executable}" --autostart'
                else:
                    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                    exe = pyw if os.path.exists(pyw) else sys.executable
                    tr_cmd = f'"{exe}" "{os.path.abspath(__file__)}" --autostart'
                cmd = ["schtasks", "/create", "/tn", task_name, "/tr", tr_cmd, "/sc", "onlogon", "/rl", "highest", "/f"]
                subprocess.run(cmd, capture_output=True, creationflags=0x08000000)
                self.log("Автозагрузка WGo обновлена")
            except Exception as e:
                self.log(f"Ошибка автозагрузки: {e}")
        else:
            try:
                cmd = ["schtasks", "/delete", "/tn", task_name, "/f"]
                subprocess.run(cmd, capture_output=True, creationflags=0x08000000)
                self.log("Автозагрузка WGo отключена")
            except Exception:
                pass

    def apply_tray_theme(self, mode):
        try:
            uxtheme = ctypes.windll.LoadLibrary("uxtheme.dll")
            m = str(mode).capitalize()
            code = 2 if m == "Dark" else (3 if m == "Light" else 1)
            uxtheme[135](code)
            uxtheme[136]()
        except Exception:
            pass

    def _refresh_all_themed(self, root):
        if root is None:
            return
        if hasattr(root, "refresh_theme"):
            try:
                root.refresh_theme()
            except Exception:
                pass
        for child in root.findChildren(QWidget):
            if hasattr(child, "refresh_theme"):
                try:
                    child.refresh_theme()
                except Exception:
                    pass

    def _apply_tooltip_style(self):
        app_inst = QApplication.instance()
        if not app_inst:
            return
        pal = self.get_palette()
        app_inst.setStyleSheet(
            f"QToolTip {{ background-color: {pal['surface']}; color: {pal['text']}; border: 1px solid {pal['border_strong']}; "
            f"border-radius: 6px; padding: 4px 8px; font-family: 'Segoe UI'; font-size: 12px; }}"
        )

    def _apply_live_theme(self):
        self._invalidate_palette()
        self.apply_tray_theme("Dark" if self.is_dark() else "Light")
        self.setStyleSheet(f"QMainWindow {{ background-color: {self.theme_color('bg')}; }}")
        self._apply_tooltip_style()
        apply_dwm_titlebar_theme(self, self.is_dark())
        self._refresh_all_themed(self)
        self._recolor_logs()
        if self.whats_new_win is not None:
            apply_dwm_titlebar_theme(self.whats_new_win, self.is_dark())
            self._refresh_all_themed(self.whats_new_win)
        self._refresh_trees()
        if hasattr(self, "root_widget") and self.root_widget:
            self.root_widget.update()
        self._sync_theme_editor_ui()

    def _revert_unsaved_theme(self):
        saved_preset = self.config.get("theme_preset", "system")
        raw_tc = self.config.get("theme_colors")
        saved_tc = dict(raw_tc) if isinstance(raw_tc, dict) else {}
        saved_acc = self.config.get("accent_color", "#0ea5e9")
        saved_wp = str(self.config.get("theme_bg_image", "") or "")
        try:
            saved_dim = max(20, min(95, int(self.config.get("theme_bg_dim", 72))))
        except Exception:
            saved_dim = 72
        saved_mode = self.config.get("theme", "System")
        dirty = (
            self.temp_theme_preset != saved_preset
            or self.temp_theme_colors != saved_tc
            or self.temp_accent_color != saved_acc
            or self.temp_bg_image != saved_wp
            or self.temp_bg_dim != saved_dim
            or self.appearance_mode != saved_mode
        )
        if not dirty:
            return
        self.appearance_mode = saved_mode
        self.temp_theme_preset = saved_preset
        self.temp_theme_colors = saved_tc
        self.temp_accent_color = saved_acc
        self.temp_bg_image = saved_wp
        self.temp_bg_dim = saved_dim
        self._load_wallpaper(saved_wp)
        self._apply_live_theme()
        self.apply_accent_color(saved_acc)
        self.check_settings_changes()

    def change_theme(self, new_mode):
        if new_mode not in ("Dark", "Light", "System"):
            new_mode = "Dark"
        self.appearance_mode = new_mode
        self.config["theme"] = new_mode
        self._apply_live_theme()

    def apply_accent_color(self, color):
        self.temp_accent_color = color

        if hasattr(self, 'settings_btn') and self.settings_btn:
            self.settings_btn.refresh_theme()

        if self.credits_frame is not None:
            if hasattr(self, "credits_title") and self.credits_title:
                self.credits_title.configure(text_color=color)
            if hasattr(self, "feedback_btn") and self.feedback_btn:
                self.feedback_btn.configure(
                    fg_color="transparent", border_color=color,
                    text_color=("#18181b", color), hover_color=("#e6e6ec", "#1a1a22")
                )

        if hasattr(self, 'method_menu'):
            self.method_menu.configure(button_color=color, button_hover_color=color)

        if hasattr(self, 'nav_buttons') and self.nav_buttons:
            for b in self.nav_buttons.values():
                b.set_accent(color)
        if hasattr(self, 'logo_widget') and self.logo_widget:
            self.logo_widget.set_accent(color)

        if hasattr(self, 'drop_zone_tune') and self.drop_zone_tune:
            self.drop_zone_tune.refresh_theme()
        if hasattr(self, 'sites_segment') and self.sites_segment:
            self.sites_segment.set_accent(color)
        if hasattr(self, 'cm_segment') and self.cm_segment:
            self.cm_segment.set_accent(color)
        if hasattr(self, 'gen_mode_seg') and self.gen_mode_seg:
            self.gen_mode_seg.set_accent(color)
        if hasattr(self, 'gen_progress') and self.gen_progress:
            self.gen_progress.set_accent(color)
        if hasattr(self, 'cm_scroll') and self.cm_scroll:
            self.cm_scroll.set_hover_color(color)
        if hasattr(self, 'gen_feed_scroll') and self.gen_feed_scroll:
            self.gen_feed_scroll.set_hover_color(color)
        if hasattr(self, 'diag_segment') and self.diag_segment:
            self.diag_segment.set_accent(color)
        if hasattr(self, 'diag_tracker_scroll') and self.diag_tracker_scroll:
            self.diag_tracker_scroll.set_hover_color(color)
        if hasattr(self, 'trk_apps_scroll') and self.trk_apps_scroll:
            self.trk_apps_scroll.set_hover_color(color)
        for row in getattr(self, '_tracker_app_rows', {}).values():
            row.refresh_theme()
        if hasattr(self, 'sites_scroll') and self.sites_scroll:
            self.sites_scroll.set_hover_color(color)
        if hasattr(self, 'services_scroll') and self.services_scroll:
            self.services_scroll.set_hover_color(color)
        if hasattr(self, 'net_settings_scroll') and self.net_settings_scroll:
            self.net_settings_scroll.set_hover_color(color)

        if hasattr(self, 'save_settings_btn') and self.save_settings_btn:
            self.save_settings_btn.configure(fg_color="transparent", border_color=color, text_color=("#18181b", color), hover_color=("#e8e8e8", "#1a1a20"))
        if hasattr(self, 'wp_dim_slider') and self.wp_dim_slider:
            self.wp_dim_slider.setStyleSheet(
                f"QSlider::groove:horizontal {{ height: 4px; background: rgba(130,130,145,0.35); border-radius: 2px; }}"
                f"QSlider::sub-page:horizontal {{ height: 4px; background: {color}; border-radius: 2px; }}"
                f"QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: {color}; border: 2px solid #ffffff; }}"
            )

        if self.settings_window is not None:
            if hasattr(self, 'settings_segment') and self.settings_segment:
                self.settings_segment.set_accent(color)
            for w in self.settings_window.findChildren(QWidget):
                if isinstance(w, ToggleSwitch):
                    w.configure(progress_color=color)
                elif isinstance(w, StyledCheckBox):
                    w.configure(fg_color=color, hover_color=color)
                elif isinstance(w, OptionMenuWidget):
                    w.configure(button_color=color, button_hover_color=color)
                elif isinstance(w, ListTileButton):
                    w.set_accent(color)
                elif isinstance(w, StyledButton) and not w.property("wgo_neutral") and w not in (
                    getattr(self, 'clear_cache_btn', None),
                    getattr(self, 'clear_hosts_btn', None),
                    getattr(self, 'reset_tg_secret_btn', None),
                    getattr(self, 'reset_settings_btn', None),
                    getattr(self, 'save_settings_btn', None)
                ):
                    w.configure(border_color=color, text_color=("#18181b", color))
            self._refresh_trees()

    def preview_accent_color(self, color):
        self.temp_accent_color = color
        self.apply_accent_color(color)
        self._sync_theme_editor_ui()
        if self.settings_window is not None:
            self.check_settings_changes()

    def pick_accent_color(self):
        col = QColorDialog.getColor(QColor(self.temp_accent_color), self, "Выберите акцентный цвет")
        if col.isValid():
            self.preview_accent_color(col.name())

    def _sync_theme_editor_ui(self):
        if self.settings_window is None:
            return
        pal = self.get_palette()
        swatches = getattr(self, "_theme_swatches", None)
        if swatches:
            for rk, sw in swatches.items():
                if rk == "accent":
                    sw.set_color(self.temp_accent_color)
                else:
                    sw.set_color(pal.get(rk, "#080808"))
        for pid, card in getattr(self, "_theme_preset_cards", {}).items():
            card.set_active(pid == self.temp_theme_preset)
            card.refresh_theme()
        if hasattr(self, "wp_name_lbl") and self.wp_name_lbl:
            if self.temp_bg_image and os.path.exists(self.temp_bg_image):
                bn = os.path.basename(self.temp_bg_image)
                if len(bn) > 18:
                    bn = bn[:15] + "..."
                self.wp_name_lbl.configure(text=bn, text_color="@text")
            else:
                self.wp_name_lbl.configure(text="Не выбрано", text_color="#888888")
        if hasattr(self, "wp_clear_btn") and self.wp_clear_btn:
            self.wp_clear_btn.setVisible(bool(self.temp_bg_image))
        if hasattr(self, "wp_dim_slider") and self.wp_dim_slider:
            self.wp_dim_slider.blockSignals(True)
            self.wp_dim_slider.setValue(int(self.temp_bg_dim))
            self.wp_dim_slider.blockSignals(False)
            self.wp_dim_slider.setEnabled(bool(self.temp_bg_image))
        if hasattr(self, "wp_dim_val_lbl") and self.wp_dim_val_lbl:
            self.wp_dim_val_lbl.configure(text=f"{int(self.temp_bg_dim)}%")

    def _select_theme_preset(self, pid):
        p_def = self._find_theme_preset(pid)
        if not p_def:
            return
        self.temp_theme_preset = pid
        if pid == "system":
            self.appearance_mode = "System"
            self.temp_theme_colors = {}
        else:
            cols = p_def.get("colors", {})
            self.temp_theme_colors = {k: cols[k] for k in _THEME_COLOR_KEYS if k in cols}
            self.appearance_mode = "Dark" if _hex_luma(self.temp_theme_colors.get("bg", "#080808")) < 128.0 else "Light"
            if cols.get("accent") and pid not in ("oled", "light"):
                self.temp_accent_color = cols["accent"]
            if pid.startswith("user_"):
                if "bg_image" in p_def:
                    wp = str(p_def.get("bg_image") or "")
                    self.temp_bg_image = wp if (wp and os.path.exists(wp)) else ""
                    self._load_wallpaper(self.temp_bg_image)
                if "bg_dim" in p_def:
                    try:
                        self.temp_bg_dim = max(20, min(95, int(p_def.get("bg_dim", 72))))
                    except Exception:
                        pass
        self._apply_live_theme()
        self.apply_accent_color(self.temp_accent_color)
        self.check_settings_changes()

    def _pick_theme_role(self, role):
        if role == "accent":
            self.pick_accent_color()
            return
        cur = self.get_palette().get(role, "#080808")
        titles = {
            "bg": "Цвет фона окна", "sidebar": "Цвет боковой панели",
            "card": "Цвет карточек", "border": "Цвет рамок и линий", "text": "Цвет текста"
        }
        col = QColorDialog.getColor(QColor(cur), self, titles.get(role, "Выберите цвет"))
        if not col.isValid():
            return
        pal = self.get_palette()
        new_tc = {k: pal[k] for k in _THEME_COLOR_KEYS}
        new_tc[role] = col.name()
        if role == "bg":
            was_dark = _hex_luma(cur) < 128.0
            now_dark = _hex_luma(col.name()) < 128.0
            if was_dark != now_dark:
                new_tc["text"] = "#ffffff" if now_dark else "#141418"
        self.temp_theme_colors = new_tc
        self.temp_theme_preset = "custom"
        self.appearance_mode = "Dark" if _hex_luma(new_tc["bg"]) < 128.0 else "Light"
        self._apply_live_theme()
        self.apply_accent_color(self.temp_accent_color)
        self.check_settings_changes()

    def _pick_bg_image(self):
        fp, _ = QFileDialog.getOpenFileName(
            self, "Выберите фоновое изображение", "",
            "Изображения (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if not fp:
            return
        self.temp_bg_image = fp
        self._load_wallpaper(fp)
        self._apply_live_theme()
        self.check_settings_changes()

    def _clear_bg_image(self):
        self.temp_bg_image = ""
        self._load_wallpaper("")
        self._apply_live_theme()
        self.check_settings_changes()

    def _on_bg_dim_changed(self, val):
        self.temp_bg_dim = max(20, min(95, int(val)))
        if hasattr(self, "wp_dim_val_lbl") and self.wp_dim_val_lbl:
            self.wp_dim_val_lbl.configure(text=f"{self.temp_bg_dim}%")
        if hasattr(self, "root_widget") and self.root_widget:
            self.root_widget.update()
        self.check_settings_changes()

    def _rebuild_theme_presets_strip(self):
        lay = getattr(self, "_theme_presets_lay", None)
        host = getattr(self, "_theme_presets_host", None)
        if lay is None or host is None:
            return
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._theme_preset_cards = {}
        all_presets = list(THEME_PRESETS) + [
            t for t in self.config.get("custom_themes", [])
            if isinstance(t, dict) and t.get("id") and isinstance(t.get("colors"), dict)
        ]
        for p_def in all_presets:
            pid = p_def["id"]
            is_user = pid.startswith("user_")
            cols = dict(p_def["colors"])
            if pid == "system":
                sys_dark = detect_system_dark()
                cols = dict(THEME_PRESETS[1 if sys_dark else 2]["colors"])
                cols["accent"] = self.temp_accent_color
            card = ThemePresetCard(
                self, pid, p_def.get("name", "Тема"), cols,
                active=(pid == self.temp_theme_preset), deletable=is_user, parent=host
            )
            card.clicked.connect(lambda p=pid: self._select_theme_preset(p))
            if is_user:
                card.delete_clicked.connect(lambda p=pid: self._delete_custom_theme(p))
            lay.addWidget(card)
            self._theme_preset_cards[pid] = card
        lay.addStretch(1)

    def _save_custom_theme_dialog(self):
        name, ok = QInputDialog.getText(self, "Сохранить тему", "Название вашей темы:")
        if not ok:
            return
        name = name.strip()[:22]
        if not name:
            return
        pal = self.get_palette()
        colors = {k: pal[k] for k in _THEME_COLOR_KEYS}
        colors["accent"] = self.temp_accent_color
        tid = f"user_{int(time.time() * 1000)}"
        saved_wp = ""
        if self.temp_bg_image and os.path.exists(self.temp_bg_image):
            try:
                from PIL import Image
                im = Image.open(self.temp_bg_image).convert("RGB")
                if im.width > 1920 or im.height > 1200:
                    im.thumbnail((1920, 1200), Image.Resampling.LANCZOS)
                themes_dir = os.path.join(wgo_dir, "themes")
                os.makedirs(themes_dir, exist_ok=True)
                saved_wp = os.path.join(themes_dir, f"wp_{tid}.jpg")
                im.save(saved_wp, format="JPEG", quality=92)
            except Exception:
                saved_wp = self.temp_bg_image
        saved = list(self.config.get("custom_themes", []))
        saved.append({
            "id": tid, "name": name, "colors": colors,
            "bg_image": saved_wp,
            "bg_dim": int(self.temp_bg_dim)
        })
        self.config["custom_themes"] = saved
        self.temp_theme_preset = tid
        self.temp_theme_colors = {k: colors[k] for k in _THEME_COLOR_KEYS}
        self.temp_bg_image = saved_wp
        self._load_wallpaper(saved_wp)
        self.appearance_mode = "Dark" if _hex_luma(self.temp_theme_colors.get("bg", "#080808")) < 128.0 else "Light"
        self.config["theme"] = self.appearance_mode
        self.config["theme_preset"] = tid
        self.config["theme_colors"] = dict(self.temp_theme_colors)
        self.config["accent_color"] = self.temp_accent_color
        self.config["theme_bg_image"] = saved_wp
        self.config["theme_bg_dim"] = int(self.temp_bg_dim)
        self.save_config()
        self._rebuild_theme_presets_strip()
        self._sync_theme_editor_ui()
        self.check_settings_changes()
        self.log(f"Сохранена пользовательская тема «{name}»", tag="success")

    def _delete_custom_theme(self, tid):
        old_item = next((t for t in self.config.get("custom_themes", []) if isinstance(t, dict) and t.get("id") == tid), None)
        saved = [t for t in self.config.get("custom_themes", []) if not (isinstance(t, dict) and t.get("id") == tid)]
        self.config["custom_themes"] = saved
        if old_item:
            old_wp = str(old_item.get("bg_image") or "")
            themes_dir = os.path.normcase(os.path.join(wgo_dir, "themes"))
            if old_wp and os.path.normcase(old_wp).startswith(themes_dir) and old_wp != self.temp_bg_image and os.path.exists(old_wp):
                try:
                    os.remove(old_wp)
                except Exception:
                    pass
        if self.temp_theme_preset == tid:
            self.temp_theme_preset = "custom"
        if self.config.get("theme_preset") == tid:
            self.config["theme_preset"] = "custom"
        self.save_config()
        self._rebuild_theme_presets_strip()
        self._sync_theme_editor_ui()

    def _encode_theme_code(self):
        import io
        import struct
        pal = self.get_palette()
        cur_p = self._find_theme_preset(self.temp_theme_preset)
        nm = cur_p.get("name", "MyTheme") if cur_p else "MyTheme"
        payload = {
            "n": nm[:20],
            "c": [pal[k] for k in _THEME_COLOR_KEYS] + [self.temp_accent_color],
            "d": int(self.temp_bg_dim),
        }
        meta = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        wp_path = str(getattr(self, "temp_bg_image", "") or "").strip()
        if wp_path and os.path.exists(wp_path):
            try:
                from PIL import Image
                im = Image.open(wp_path).convert("RGB")
                img_bytes = b""
                for w, h, q in ((300, 180, 34), (240, 144, 28), (192, 115, 22), (160, 96, 18), (128, 76, 14)):
                    cp = im.copy()
                    cp.thumbnail((w, h), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    try:
                        cp.save(buf, format="WEBP", quality=q, method=6)
                    except Exception:
                        buf = io.BytesIO()
                        cp.save(buf, format="JPEG", quality=max(18, q), optimize=True)
                    cand = buf.getvalue()
                    blob = struct.pack(">H", len(meta)) + meta + cand
                    code_cand = "WGT2-" + base64.urlsafe_b64encode(blob).decode("ascii").rstrip("=")
                    img_bytes = cand
                    if len(code_cand) <= 1900:
                        return code_cand
                if img_bytes:
                    blob = struct.pack(">H", len(meta)) + meta + img_bytes
                    return "WGT2-" + base64.urlsafe_b64encode(blob).decode("ascii").rstrip("=")
            except Exception:
                pass
        return "WGT-" + base64.urlsafe_b64encode(meta).decode("ascii").rstrip("=")

    def _copy_theme_code(self):
        code = self._encode_theme_code()
        QApplication.clipboard().setText(code)
        if code.startswith("WGT2-"):
            self.log(f"Код темы с картинкой скопирован ({len(code)} симв.)")
        else:
            self.log("Код темы скопирован в буфер обмена")
        if hasattr(self, "theme_copy_btn") and self.theme_copy_btn:
            self.theme_copy_btn.configure(text="Готово!")
            QTimer.singleShot(1400, lambda: self.theme_copy_btn.configure(text="Код") if self._alive and hasattr(self, "theme_copy_btn") and self.theme_copy_btn else None)

    def _import_theme_code_dialog(self):
        import io
        import struct
        code, ok = QInputDialog.getText(self, "Импорт темы", "Вставьте код темы (WGT-... или WGT2-...):")
        if not ok or not code.strip():
            return
        txt = re.sub(r"\s+", "", code.strip())
        is_v2 = False
        if txt.startswith("WGT2-"):
            is_v2 = True
            txt = txt[5:]
        elif txt.startswith("WGT-"):
            txt = txt[4:]
        try:
            pad = "=" * ((4 - len(txt) % 4) % 4)
            raw_bytes = base64.urlsafe_b64decode(txt + pad)
            img_bytes = b""
            if is_v2:
                if len(raw_bytes) < 4:
                    raise ValueError("bad v2")
                mlen = struct.unpack(">H", raw_bytes[:2])[0]
                if 2 + mlen > len(raw_bytes):
                    raise ValueError("bad meta len")
                data = json.loads(raw_bytes[2:2 + mlen].decode("utf-8"))
                img_bytes = raw_bytes[2 + mlen:]
            else:
                data = json.loads(raw_bytes.decode("utf-8"))
            cols = data.get("c", [])
            if not isinstance(cols, list) or len(cols) != 6:
                raise ValueError("bad format")
            for h in cols:
                if not isinstance(h, str) or not QColor(h).isValid():
                    raise ValueError("bad color")
            new_tc = {k: cols[i] for i, k in enumerate(_THEME_COLOR_KEYS)}
            acc = cols[5]
            name = str(data.get("n") or "Импорт").strip()[:22]
            tid = f"user_{int(time.time() * 1000)}"
            full_c = dict(new_tc)
            full_c["accent"] = acc
            new_wp_path = ""
            if img_bytes:
                try:
                    from PIL import Image
                    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                    themes_dir = os.path.join(wgo_dir, "themes")
                    os.makedirs(themes_dir, exist_ok=True)
                    new_wp_path = os.path.join(themes_dir, f"wp_{tid}.jpg")
                    im.save(new_wp_path, format="JPEG", quality=92)
                except Exception:
                    new_wp_path = ""
            new_dim = self.temp_bg_dim
            if "d" in data:
                try:
                    new_dim = max(20, min(95, int(data["d"])))
                except Exception:
                    pass
            saved = list(self.config.get("custom_themes", []))
            saved.append({"id": tid, "name": name, "colors": full_c, "bg_image": new_wp_path, "bg_dim": int(new_dim)})
            self.config["custom_themes"] = saved
            self.temp_theme_preset = tid
            self.temp_theme_colors = new_tc
            self.temp_accent_color = acc
            self.temp_bg_dim = int(new_dim)
            self.temp_bg_image = new_wp_path
            self._load_wallpaper(new_wp_path)
            self.appearance_mode = "Dark" if _hex_luma(new_tc["bg"]) < 128.0 else "Light"
            self.config["theme"] = self.appearance_mode
            self.config["theme_preset"] = tid
            self.config["theme_colors"] = dict(new_tc)
            self.config["accent_color"] = acc
            self.config["theme_bg_image"] = new_wp_path
            self.config["theme_bg_dim"] = int(new_dim)
            self.save_config()
            self._rebuild_theme_presets_strip()
            self._apply_live_theme()
            self.apply_accent_color(acc)
            self.check_settings_changes()
            if new_wp_path:
                self.log(f"Импортирована тема «{name}» с обоями", tag="success")
            else:
                self.log(f"Импортирована тема «{name}»", tag="success")
        except Exception:
            QMessageBox.warning(self, "Импорт темы", "Неверный код темы. Проверьте, что строка скопирована полностью.")

    def _reset_theme_only(self):
        self.temp_theme_preset = "system"
        self.temp_theme_colors = {}
        self.temp_accent_color = "#0ea5e9"
        self.temp_bg_image = ""
        self.temp_bg_dim = 72
        self.appearance_mode = "System"
        self._load_wallpaper("")
        self._apply_live_theme()
        self.apply_accent_color("#0ea5e9")
        self.check_settings_changes()

    def open_list_file(self, filename):
        filepath = os.path.join(lists_path, filename)
        if not os.path.exists(lists_path):
            os.makedirs(lists_path)
        if not os.path.exists(filepath):
            with open(filepath, 'w', encoding='utf-8') as f:
                pass
        try:
            os.startfile(filepath)
            self.log(f"Открыт файл конфигурации: {filename}")
        except Exception as e:
            self.log(f"Ошибка открытия {filename}: {e}")

    def _add_settings_category(self, title, top_pad=20):
        self._settings_content_lay.addSpacing(top_pad)
        lbl = ThemedLabel(self, title, self._settings_content, font_spec=("Segoe UI", 16, "bold"), text_color="#888888", align=Qt.AlignmentFlag.AlignCenter)
        self._settings_content_lay.addWidget(lbl)
        self._settings_content_lay.addSpacing(5)
        frame = RoundedFrame(self, self._settings_content, fg_color=("#e8e8e8", "#121212"), border_color=("#d1d1d1", "#1f1f1f"), border_width=1, corner_radius=20)
        flay = QVBoxLayout(frame)
        flay.setContentsMargins(0, 0, 0, 0)
        flay.setSpacing(0)
        wrap = QHBoxLayout()
        wrap.setContentsMargins(20, 5, 20, 5)
        wrap.addWidget(frame)
        self._settings_content_lay.addLayout(wrap)
        return frame, flay

    def _add_setting_switch(self, parent_frame, parent_lay, text, variable, command=None, pad_top=4, pad_bottom=4, font_size=13, onvalue=True, offvalue=False):
        sw = ToggleSwitch(self, text, variable, command=command, parent=parent_frame, font_size=font_size, progress_color="#2eb82e", onvalue=onvalue, offvalue=offvalue)
        row = QHBoxLayout()
        row.setContentsMargins(0, pad_top, 0, pad_bottom)
        row.addWidget(sw)
        row.addStretch()
        parent_lay.addLayout(row)
        return sw

    def _add_setting_checkbox(self, parent, text, variable, command=None):
        cb = StyledCheckBox(self, text, variable, command=command, parent=parent, fg_color="#2eb82e", hover_color="#248f24", font_size=12)
        lay = QHBoxLayout(parent)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(cb)
        lay.addStretch()
        return cb

    def _create_sub_section(self, parent_frame, parent_lay, active_fn, pad_left=38, pad_right=25, pad_top=2, pad_bottom=15):
        wrapper = QWidget(parent_frame)
        w_lay = QVBoxLayout(wrapper)
        w_lay.setContentsMargins(pad_left, pad_top, pad_right, pad_bottom)
        w_lay.setSpacing(0)
        parent_lay.addWidget(wrapper)
        rows = []

        def add_item(is_last=False):
            r = TreeConnectorRow(self, is_last=is_last, parent=wrapper)
            w_lay.addWidget(r)
            rows.append(r)
            return r.content

        def update_color():
            c = self.temp_accent_color if active_fn() else ("#d0d0d0", "#222222")
            for r in rows:
                r.set_line_color(c)

        if not hasattr(self, "_tree_updaters"):
            self._tree_updaters = []
        self._tree_updaters.append(update_color)
        return wrapper, w_lay, add_item

    def _refresh_trees(self):
        for fn in getattr(self, "_tree_updaters", []):
            try:
                fn()
            except Exception:
                pass

    def _make_settings_card(self, parent, title=None):
        card = RoundedFrame(self, parent, fg_color=("#e9e9ed", "#0c0c0e"), border_color=("#d4d4dc", "#1c1c21"), border_width=1, corner_radius=18)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)
        if title:
            lay.addWidget(ThemedLabel(self, title, card, font_spec=("Segoe UI", 14, "bold"), text_color="#888888"))
        return card, lay

    def _switch_settings_tab(self, key):
        tab_map = {"general": 0, "network": 1, "appearance": 2, "system": 3}
        idx = tab_map.get(key, 0)
        if hasattr(self, "settings_pages_stack") and self.settings_pages_stack:
            self.settings_pages_stack.slide_to(idx)
        if hasattr(self, "reset_settings_btn") and self.reset_settings_btn:
            self.reset_settings_btn.setVisible(idx == 3)

    def open_settings(self):
        if self.settings_window is not None:
            self._refresh_tg_link_display()
            return

        self.settings_window = RoundedFrame(self, self.settings_slot, fg_color="transparent", corner_radius=0)
        sw_lay = QVBoxLayout(self.settings_window)
        sw_lay.setContentsMargins(22, 18, 22, 16)
        sw_lay.setSpacing(14)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        hdr.setSpacing(12)
        self.settings_title_lbl = ThemedLabel(
            self, "Настройки", self.settings_window,
            font_spec=("Segoe UI", 18, "bold"), text_color=("#000000", "#ffffff")
        )
        hdr.addWidget(self.settings_title_lbl)
        hdr.addStretch(1)
        self.settings_segment = SegmentedControl(
            self,
            [("general", "Общие"), ("network", "Сеть и DPI"), ("appearance", "Интерфейс"), ("system", "Система")],
            accent_color=self.temp_accent_color, parent=self.settings_window, height=34
        )
        self.settings_segment.setFixedWidth(452)
        self.settings_segment.changed.connect(self._switch_settings_tab)
        hdr.addWidget(self.settings_segment)
        sw_lay.addLayout(hdr)

        self._tree_updaters = []
        self.settings_pages_stack = SlidingStackedWidget(self, self.settings_window, orientation="horizontal", duration_ms=170, bg_color=("#f2f2f2", "#080808"))
        self.settings_pages_stack.setStyleSheet("background: transparent;")

        p_gen = QWidget(self.settings_pages_stack)
        p_gen.setStyleSheet("background: transparent;")
        pg_lay = QVBoxLayout(p_gen)
        pg_lay.setContentsMargins(0, 0, 0, 0)
        pg_lay.setSpacing(14)

        gen_top = QHBoxLayout()
        gen_top.setSpacing(14)

        self.config_frame, cfg_lay = self._make_settings_card(p_gen, "Автозагрузка")
        self.autostart_switch = self._add_setting_switch(self.config_frame, cfg_lay, "Включить автозагрузку", self.autostart_var, self.update_sub_settings_state, pad_top=2, pad_bottom=0, font_size=13)
        self.autostart_switch.setToolTip("Запускать WGo автоматически при входе в Windows в свернутом виде")
        self.sub_frame, sub_lay, add_auto_item = self._create_sub_section(self.config_frame, cfg_lay, lambda: self.autostart_var.get(), pad_left=14, pad_right=0, pad_top=0, pad_bottom=4)
        self.proxy_check = self._add_setting_checkbox(add_auto_item(is_last=False), "Автозапуск Telegram прокси", self.auto_proxy_var)
        self.proxy_check.setToolTip("Сразу поднимать локальный MTProto-прокси при старте WGo через автозагрузку")
        self.dpi_check = self._add_setting_checkbox(add_auto_item(is_last=True), "Автозапуск обхода DPI", self.auto_dpi_var, self.update_sub_settings_state)
        self.dpi_check.setToolTip("Сразу включать выбранный метод обхода DPI при старте через автозагрузку")
        _, _, add_dpi_item = self._create_sub_section(self.sub_frame, sub_lay, lambda: self.autostart_var.get() and self.auto_dpi_var.get(), pad_left=24, pad_right=0, pad_top=2, pad_bottom=0)
        methods_list = list(self.methods.keys()) if self.methods else ["Нет методов"]
        dpi_item_box = add_dpi_item(is_last=True)
        dm_lay = QHBoxLayout(dpi_item_box)
        dm_lay.setContentsMargins(0, 0, 0, 0)
        self.auto_method_menu = OptionMenuWidget(
            self, values=self._get_method_dropdown_values(), variable=self.auto_dpi_method_var, parent=dpi_item_box,
            fg_color=("#dcdcdc", "#1a1a1a"), dropdown_fg_color=("#dcdcdc", "#1a1a1a"),
            dropdown_hover_color=("#cfcfcf", "#252525"), text_color=("#1a1a1a", "#ffffff"),
            button_color=self.temp_accent_color, width=210, height=28, corner_radius=6
        )
        self.auto_method_menu.setToolTip("Метод обхода, который будет запускаться при автозагрузке Windows")
        dm_lay.addWidget(self.auto_method_menu)
        dm_lay.addStretch()
        self.tg_proc_switch = self._add_setting_switch(self.config_frame, cfg_lay, "Запускать прокси при старте Telegram", self.auto_tg_process_var, pad_top=4, pad_bottom=0, font_size=13)
        self.tg_proc_switch.setToolTip("Автоматически включает MTProto-прокси, как только вы открываете Telegram на ПК")
        cfg_lay.addStretch(1)
        gen_top.addWidget(self.config_frame, 1)

        self.behavior_frame, beh_lay = self._make_settings_card(p_gen, "Приложение")
        action_opts = list(self._win_action_to_ru.values())
        beh_lay.addWidget(ThemedLabel(self, "При нажатии «Свернуть» (-):", self.behavior_frame, font_spec=("Segoe UI", 12, "bold"), text_color="#888888"))
        self.minimize_action_menu = OptionMenuWidget(
            self, values=action_opts, variable=self.minimize_action_var,
            parent=self.behavior_frame, fg_color=("#dcdcdc", "#1a1a1a"),
            dropdown_fg_color=("#dcdcdc", "#1a1a1a"), dropdown_hover_color=("#cfcfcf", "#252525"),
            text_color=("#1a1a1a", "#ffffff"), button_color=self.temp_accent_color, height=32, corner_radius=8
        )
        self.minimize_action_menu.setToolTip("Что делать при нажатии кнопки сворачивания окна")
        beh_lay.addWidget(self.minimize_action_menu)
        beh_lay.addWidget(ThemedLabel(self, "При нажатии «Закрыть» (×):", self.behavior_frame, font_spec=("Segoe UI", 12, "bold"), text_color="#888888"))
        self.close_action_menu = OptionMenuWidget(
            self, values=action_opts, variable=self.close_action_var,
            parent=self.behavior_frame, fg_color=("#dcdcdc", "#1a1a1a"),
            dropdown_fg_color=("#dcdcdc", "#1a1a1a"), dropdown_hover_color=("#cfcfcf", "#252525"),
            text_color=("#1a1a1a", "#ffffff"), button_color=self.temp_accent_color, height=32, corner_radius=8
        )
        self.close_action_menu.setToolTip("Что делать при нажатии на крестик закрытия окна")
        beh_lay.addWidget(self.close_action_menu)
        beh_lay.addSpacing(4)
        self.close_services_switch = self._add_setting_switch(self.behavior_frame, beh_lay, "Завершать все процессы при выходе", self.close_services_on_exit_var, pad_top=2, pad_bottom=0, font_size=13)
        self.close_services_switch.setToolTip("Останавливает обход DPI, прокси Telegram и очищает hosts при полном выходе из WGo")
        beh_lay.addStretch(1)
        gen_top.addWidget(self.behavior_frame, 1)
        pg_lay.addLayout(gen_top)

        self.update_frame, upd_lay = self._make_settings_card(p_gen, "Обновления")
        upd_body = QHBoxLayout()
        upd_body.setSpacing(16)
        upd_left = QVBoxLayout()
        upd_left.setSpacing(6)
        self.disable_updates_switch = self._add_setting_switch(
            self.update_frame, upd_left, "Поиск обновлений программы", self.disable_updates_var,
            self.update_update_settings_state, pad_top=0, pad_bottom=0, font_size=13,
            onvalue=False, offvalue=True
        )
        self.disable_updates_switch.setToolTip("Проверять выход новых версий WGo и предлагать автообновление")
        _, _, add_upd_item = self._create_sub_section(self.update_frame, upd_left, lambda: not self.disable_updates_var.get(), pad_left=14, pad_right=0, pad_top=0, pad_bottom=0)
        upd_sub = add_upd_item(is_last=True)
        us_lay = QHBoxLayout(upd_sub)
        us_lay.setContentsMargins(0, 0, 0, 0)
        us_lay.setSpacing(10)
        self.update_interval_lbl = ThemedLabel(self, "Интервал автопроверки (30 - 3600 сек):", upd_sub, font_spec=("Segoe UI", 12, "bold"), text_color="#888888")
        us_lay.addWidget(self.update_interval_lbl)

        def validate_interval():
            val = re.sub(r'[^0-9]', '', self.update_interval_var.get())
            self.update_interval_var.set(str(max(30, min(3600, int(val)))) if val else "60")

        self.update_interval_entry = StyledEntry(self, self.update_interval_var, parent=upd_sub, width=82, height=30, corner_radius=8, on_focus_out=validate_interval)
        self.update_interval_entry.setToolTip("Как часто WGo проверяет выход новой версии в фоне (в секундах)")
        us_lay.addWidget(self.update_interval_entry)
        us_lay.addStretch()
        self.auto_update_db_switch = self._add_setting_switch(
            self.update_frame, upd_left, "Обновлять методы и списки при запуске", self.auto_update_db_var,
            None, pad_top=6, pad_bottom=0, font_size=13
        )
        self.auto_update_db_switch.setToolTip("При каждом запуске тихо подтягивает свежие методы обхода и списки доменов без переустановки программы (ваши личные методы и исключения не трогает)")
        upd_body.addLayout(upd_left, 1)

        upd_btns = QVBoxLayout()
        upd_btns.setContentsMargins(0, 0, 0, 0)
        upd_btns.setSpacing(8)
        upd_btns.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.settings_check_upd_btn = StyledButton(
            self, text="ПРОВЕРИТЬ ОБНОВЛЕНИЯ", command=self.force_update_check, parent=self.update_frame,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#e6e6ec", "#1a1a22"),
            border_width=2, border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color),
            width=232, height=36, corner_radius=10
        )
        self.settings_check_upd_btn.setToolTip("Проверить выход новой версии самой программы WGo прямо сейчас")
        upd_btns.addWidget(self.settings_check_upd_btn)
        self.btn_sync_db = StyledButton(
            self, text="ОБНОВИТЬ БАЗУ МЕТОДОВ",
            command=lambda: self.sync_cloud_database(include_methods=True, include_lists=True, silent=False),
            parent=self.update_frame,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#e6e6ec", "#1a1a22"),
            border_width=2, border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color),
            width=232, height=36, corner_radius=10
        )
        self.btn_sync_db.setToolTip("Скачать свежие методы обхода и списки доменов с GitHub прямо сейчас без обновления программы")
        upd_btns.addWidget(self.btn_sync_db)
        upd_body.addLayout(upd_btns, 0)
        upd_lay.addLayout(upd_body)
        pg_lay.addWidget(self.update_frame)
        pg_lay.addStretch(1)
        self.settings_pages_stack.addWidget(p_gen)

        self.net_settings_scroll = SmoothScrollArea(self, self.settings_pages_stack, thumb_color=("#c4c4ca", "#24242a"), hover_color=self.temp_accent_color)
        p_net = QWidget(self.net_settings_scroll)
        p_net.setStyleSheet("background: transparent;")
        pn_lay = QVBoxLayout(p_net)
        pn_lay.setContentsMargins(0, 0, 6, 4)
        pn_lay.setSpacing(14)

        self.mtproto_frame, mt_lay = self._make_settings_card(p_net)
        mt_top = QHBoxLayout()
        mt_top.setSpacing(10)
        mt_top.addWidget(ThemedLabel(self, "Прокси MTProto", self.mtproto_frame, font_spec=("Segoe UI", 14, "bold"), text_color="#888888"))
        mt_top.addStretch(1)
        mt_top.addWidget(ThemedLabel(self, "Порт (1 - 65535):", self.mtproto_frame, font_spec=("Segoe UI", 12, "bold"), text_color="#888888"))

        def validate_tg_port():
            val = re.sub(r'[^0-9]', '', self.tg_port_var.get())
            port_num = max(1, min(65535, int(val))) if val else 1443
            self.tg_port_var.set(str(port_num))
            self._refresh_tg_link_display()

        self.tg_port_entry = StyledEntry(self, self.tg_port_var, parent=self.mtproto_frame, width=82, height=30, corner_radius=8, on_focus_out=validate_tg_port)
        self.tg_port_entry.setToolTip("Локальный порт прокси MTProto (по умолчанию 1443; поменяйте, если занят)")
        mt_top.addWidget(self.tg_port_entry)
        mt_lay.addLayout(mt_top)

        sw_sec = self._add_setting_switch(self.mtproto_frame, mt_lay, "Постоянный секрет MTProto", self.fixed_tg_secret_var, pad_top=0, pad_bottom=2, font_size=13)
        sw_sec.setToolTip("Сохраняет один и тот же ключ прокси, чтобы не переподключать Telegram заново")

        self.tg_link_var = ObservableVar("")
        link_row = QHBoxLayout()
        link_row.setSpacing(8)
        self.tg_link_entry = StyledEntry(
            self, self.tg_link_var, parent=self.mtproto_frame, font_spec=("Consolas", 11),
            width=360, height=34, corner_radius=8, text_color=("#555555", "#9ca3af")
        )
        self.tg_link_entry.setFixedWidth(16777215)
        self.tg_link_entry.setMinimumWidth(140)
        self.tg_link_entry.setReadOnly(True)
        link_row.addWidget(self.tg_link_entry, 1)

        self.copy_tg_link_btn = StyledButton(
            self, text="КОПИРОВАТЬ", command=self.copy_tg_link, parent=self.mtproto_frame,
            fg_color="transparent", hover_color=("#e6e6ec", "#1a1a22"),
            border_width=2, border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color),
            width=116, height=34, corner_radius=9, font_spec=("Segoe UI", 11, "bold")
        )
        self.copy_tg_link_btn.setToolTip("Скопировать ссылку подключения MTProto-прокси для Telegram")
        link_row.addWidget(self.copy_tg_link_btn)

        self.reset_tg_secret_btn = StyledButton(
            self, text="СБРОСИТЬ СЕКРЕТ", command=self.reset_tg_secret, parent=self.mtproto_frame,
            fg_color="transparent", hover_color=("#ffdbdb", "#2b1010"),
            border_width=2, border_color="#e63946", text_color="#e63946",
            width=142, height=34, corner_radius=9, font_spec=("Segoe UI", 11, "bold")
        )
        self.reset_tg_secret_btn.setToolTip("Сгенерировать новый секретный ключ для локального MTProto-прокси")
        link_row.addWidget(self.reset_tg_secret_btn)
        mt_lay.addLayout(link_row)
        self._refresh_tg_link_display()
        pn_lay.addWidget(self.mtproto_frame)

        self.lists_frame, lst_lay = self._make_settings_card(p_net, "Настройки обхода DPI")
        gf_row = QHBoxLayout()
        gf_row.setSpacing(10)
        self.game_filter_switch = ToggleSwitch(self, "Игровой фильтр (захват UDP)", self.game_filter_var, command=self.update_sub_settings_state, parent=self.lists_frame, font_size=13, progress_color=self.temp_accent_color)
        self.game_filter_switch.setToolTip("Помогает с голосовыми каналами Discord и частью онлайн-игр (порты UDP)")
        gf_row.addWidget(self.game_filter_switch)
        gf_row.addStretch(1)
        self.game_ports_lbl = ThemedLabel(self, "Порты:", self.lists_frame, font_spec=("Segoe UI", 12, "bold"), text_color="#888888")
        gf_row.addWidget(self.game_ports_lbl)

        def validate_ports():
            clean = lambda val, d: max(1, min(65535, int(re.sub(r'[^0-9]', '', str(val))))) if re.sub(r'[^0-9]', '', str(val)) else d
            start, end = clean(self.game_ports_start_var.get(), 50000), clean(self.game_ports_end_var.get(), 65535)
            if start > end:
                start, end = end, start
            self.game_ports_start_var.set(str(start))
            self.game_ports_end_var.set(str(end))

        self.port_start_entry = StyledEntry(self, self.game_ports_start_var, parent=self.lists_frame, font_spec=("Segoe UI", 12), width=64, height=28, corner_radius=7, on_focus_out=validate_ports)
        gf_row.addWidget(self.port_start_entry)
        self.game_ports_dash = ThemedLabel(self, "—", self.lists_frame, font_spec=("Segoe UI", 12), text_color="#888888")
        gf_row.addWidget(self.game_ports_dash)
        self.port_end_entry = StyledEntry(self, self.game_ports_end_var, parent=self.lists_frame, font_spec=("Segoe UI", 12), width=64, height=28, corner_radius=7, on_focus_out=validate_ports)
        gf_row.addWidget(self.port_end_entry)
        lst_lay.addLayout(gf_row)

        lst_lay.addWidget(ThemedLabel(self, "Все файлы списков и методов (папка lists):", self.lists_frame, font_spec=("Segoe UI", 12, "bold"), text_color="#888888"))
        lists_grid_wrap = QWidget(self.lists_frame)
        lists_grid_wrap.setStyleSheet("background: transparent;")
        lists_grid = QGridLayout(lists_grid_wrap)
        lists_grid.setContentsMargins(0, 0, 0, 0)
        lists_grid.setHorizontalSpacing(10)
        lists_grid.setVerticalSpacing(8)

        self.list_btns = []
        known_lists = [
            ("Домены обхода", "list-general.txt", "Основной список доменов, использующих обход DPI"),
            ("YouTube и Google", "list-google.txt", "Отдельный список доменов YouTube и сервисов Google"),
            ("Discord и CF", "list-cf.txt", "Отдельный список доменов Discord, Cloudflare и CDN"),
            ("Исключения доменов", "list-exclude.txt", "Домены, исключенные из обхода DPI"),
            ("IP-адреса обхода", "ipset-all.txt", "Список IP-адресов и подсетей для обхода"),
            ("Исключения IP", "ipset-exclude.txt", "IP-адреса, исключенные из обхода"),
            ("Авто-подбор", "list-ping.txt", "Список доменов для проверки в Авто-подборе и Генераторе"),
            ("Системный hosts", "hosts.txt", "Записи, добавляемые в системный файл hosts"),
            ("База методов", "methods.txt", "Встроенные методы обхода DPI (обновляются из облака)"),
            ("Свои методы", "methods-custom.txt", "Ваши пользовательские методы (не затираются при обновлении)"),
        ]
        known_names = {fn.lower() for _, fn, _ in known_lists}
        list_items = list(known_lists)
        if os.path.isdir(lists_path):
            try:
                for fn in sorted(os.listdir(lists_path)):
                    if fn.lower().endswith(".txt") and fn.lower() not in known_names:
                        list_items.append((os.path.splitext(fn)[0], fn, f"Файл списка {fn}"))
            except Exception:
                pass
        for idx, (title, fname, tip) in enumerate(list_items):
            tile = ListTileButton(
                self, title, fname,
                command=lambda f=fname: self.open_list_file(f),
                accent_color=self.temp_accent_color,
                parent=lists_grid_wrap
            )
            tile.setToolTip(tip)
            lists_grid.addWidget(tile, idx // 3, idx % 3)
            self.list_btns.append(tile)
        for c in range(3):
            lists_grid.setColumnStretch(c, 1)
        lst_lay.addWidget(lists_grid_wrap)
        pn_lay.addWidget(self.lists_frame)
        pn_lay.addStretch(1)
        self.net_settings_scroll.setWidget(p_net)
        self.settings_pages_stack.addWidget(self.net_settings_scroll)

        p_app = QWidget(self.settings_pages_stack)
        p_app.setStyleSheet("background: transparent;")
        pa_lay = QVBoxLayout(p_app)
        pa_lay.setContentsMargins(0, 0, 0, 0)
        pa_lay.setSpacing(12)

        presets_card, pr_lay = self._make_settings_card(p_app, None)
        pr_lay.setContentsMargins(16, 12, 16, 12)
        pr_lay.setSpacing(8)
        pr_hdr = QHBoxLayout()
        pr_hdr.setSpacing(8)
        pr_hdr.addWidget(ThemedLabel(self, "Темы оформления", presets_card, font_spec=("Segoe UI", 14, "bold"), text_color="#888888"))
        pr_hdr.addStretch(1)

        def _make_mini_btn(txt, cmd, w_px):
            b = StyledButton(
                self, text=txt, command=cmd, parent=presets_card,
                fg_color="@surface", hover_color="@surface_hover",
                text_color="@text", border_width=1, border_color="@border",
                height=26, width=w_px, corner_radius=7, font_spec=("Segoe UI", 11, "bold")
            )
            b.setProperty("wgo_neutral", True)
            return b

        self.theme_save_custom_btn = _make_mini_btn("+ Сохранить свою", self._save_custom_theme_dialog, 126)
        self.theme_save_custom_btn.setToolTip("Сохранить текущую палитру цветов в список своих тем")
        pr_hdr.addWidget(self.theme_save_custom_btn)
        self.theme_copy_btn = _make_mini_btn("Код", self._copy_theme_code, 64)
        self.theme_copy_btn.setToolTip("Скопировать код текущей темы, чтобы поделиться с друзьями")
        pr_hdr.addWidget(self.theme_copy_btn)
        self.theme_import_btn = _make_mini_btn("Импорт", self._import_theme_code_dialog, 72)
        self.theme_import_btn.setToolTip("Вставить код темы WGT-...")
        pr_hdr.addWidget(self.theme_import_btn)
        pr_lay.addLayout(pr_hdr)

        self._theme_presets_scroll = QScrollArea(presets_card)
        self._theme_presets_scroll.setWidgetResizable(True)
        self._theme_presets_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._theme_presets_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._theme_presets_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._theme_presets_scroll.setFixedHeight(74)
        self._theme_presets_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
            "QScrollBar:horizontal { background: transparent; height: 6px; margin: 2px 0 0 0; }"
            "QScrollBar::handle:horizontal { background: rgba(130,130,145,0.45); border-radius: 3px; min-width: 28px; }"
            "QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }"
        )
        self._theme_presets_host = QWidget(self._theme_presets_scroll)
        self._theme_presets_host.setStyleSheet("background: transparent;")
        self._theme_presets_lay = QHBoxLayout(self._theme_presets_host)
        self._theme_presets_lay.setContentsMargins(0, 0, 0, 2)
        self._theme_presets_lay.setSpacing(6)
        self._theme_presets_scroll.setWidget(self._theme_presets_host)
        self._rebuild_theme_presets_strip()
        pr_lay.addWidget(self._theme_presets_scroll)
        pa_lay.addWidget(presets_card)

        app_row = QHBoxLayout()
        app_row.setSpacing(12)

        self.interface_frame, int_lay = self._make_settings_card(p_app, "Свои цвета и фон")
        int_lay.setContentsMargins(16, 12, 16, 12)
        int_lay.setSpacing(10)

        sw_grid = QGridLayout()
        sw_grid.setContentsMargins(0, 0, 0, 0)
        sw_grid.setHorizontalSpacing(8)
        sw_grid.setVerticalSpacing(8)
        self._theme_swatches = {}
        pal_now = self.get_palette()
        swatch_defs = [
            ("accent", "Акцент", self.temp_accent_color),
            ("bg", "Фон окна", pal_now["bg"]),
            ("sidebar", "Панель", pal_now["sidebar"]),
            ("card", "Карточки", pal_now["card"]),
            ("border", "Рамки", pal_now["border"]),
            ("text", "Текст", pal_now["text"]),
        ]
        for idx, (rk, rtitle, rcol) in enumerate(swatch_defs):
            sw = ColorSwatchCard(self, rtitle, rcol, parent=self.interface_frame)
            sw.clicked.connect(lambda r=rk: self._pick_theme_role(r))
            sw_grid.addWidget(sw, idx // 3, idx % 3)
            self._theme_swatches[rk] = sw
        for c in range(3):
            sw_grid.setColumnStretch(c, 1)
        int_lay.addLayout(sw_grid)

        wp_row = QHBoxLayout()
        wp_row.setSpacing(8)
        wp_row.addWidget(ThemedLabel(self, "Картинка фона:", self.interface_frame, font_spec=("Segoe UI", 12, "bold"), text_color="#888888"))
        self.wp_name_lbl = ThemedLabel(self, "Не выбрано", self.interface_frame, font_spec=("Segoe UI", 12), text_color="#888888")
        wp_row.addWidget(self.wp_name_lbl, 1)
        self.wp_pick_btn = StyledButton(
            self, text="Выбрать", command=self._pick_bg_image, parent=self.interface_frame,
            fg_color="@surface", hover_color="@surface_hover", text_color="@text",
            border_width=1, border_color="@border", height=28, width=82, corner_radius=7, font_spec=("Segoe UI", 11, "bold")
        )
        self.wp_pick_btn.setProperty("wgo_neutral", True)
        self.wp_pick_btn.setToolTip("Выбрать свою картинку для фона окна WGo")
        wp_row.addWidget(self.wp_pick_btn)
        self.wp_clear_btn = StyledButton(
            self, text="×", command=self._clear_bg_image, parent=self.interface_frame,
            fg_color="transparent", hover_color=("#ffdbdb", "#2b1010"), text_color="#ff4b4b",
            border_width=1, border_color="@border", height=28, width=28, corner_radius=7, font_spec=("Segoe UI", 13, "bold")
        )
        self.wp_clear_btn.setProperty("wgo_neutral", True)
        self.wp_clear_btn.setToolTip("Убрать картинку фона")
        wp_row.addWidget(self.wp_clear_btn)
        int_lay.addLayout(wp_row)

        dim_row = QHBoxLayout()
        dim_row.setSpacing(8)
        dim_row.addWidget(ThemedLabel(self, "Затемнение фона:", self.interface_frame, font_spec=("Segoe UI", 12), text_color="#888888"))
        self.wp_dim_slider = QSlider(Qt.Orientation.Horizontal, self.interface_frame)
        self.wp_dim_slider.setRange(20, 95)
        self.wp_dim_slider.setValue(int(self.temp_bg_dim))
        self.wp_dim_slider.setToolTip("Насколько сильно затемнять фоновую картинку под интерфейсом")
        self.wp_dim_slider.valueChanged.connect(self._on_bg_dim_changed)
        self.wp_dim_slider.setStyleSheet(
            "QSlider::groove:horizontal { height: 4px; background: rgba(130,130,145,0.35); border-radius: 2px; }"
            "QSlider::handle:horizontal { width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: #ffffff; border: 1px solid #888894; }"
        )
        dim_row.addWidget(self.wp_dim_slider, 1)
        self.wp_dim_val_lbl = ThemedLabel(self, f"{int(self.temp_bg_dim)}%", self.interface_frame, font_spec=("Consolas", 11), text_color="#888888")
        self.wp_dim_val_lbl.setFixedWidth(34)
        dim_row.addWidget(self.wp_dim_val_lbl)
        int_lay.addLayout(dim_row)

        int_lay.addStretch(1)
        app_row.addWidget(self.interface_frame, 3)

        anim_card, anim_lay = self._make_settings_card(p_app, "Анимации и логи")
        anim_lay.setContentsMargins(16, 12, 16, 12)
        anim_lay.setSpacing(8)
        sw_no_anim = self._add_setting_switch(anim_card, anim_lay, "Отключить анимацию окон", self.no_animation_var, pad_top=2, pad_bottom=2, font_size=13)
        sw_no_anim.setToolTip("Мгновенное переключение вкладок без плавного скольжения (экономит ресурсы на слабых ПК)")
        sw_no_logo = self._add_setting_switch(anim_card, anim_lay, "Отключить анимацию логотипа", self.no_logo_animation_var, pad_top=2, pad_bottom=2, font_size=13)
        sw_no_logo.setToolTip("Убирает вращение и свечение логотипа WGo в боковой панели")
        sw_no_seas = self._add_setting_switch(anim_card, anim_lay, "Отключить сезонные украшения", self.disable_seasonal_var, pad_top=2, pad_bottom=4, font_size=13)
        sw_no_seas.setToolTip("Выключает новогодний снег, гирлянду и праздничную шапку на логотипе")

        log_font_row = QHBoxLayout()
        log_font_row.setSpacing(8)
        log_font_row.addWidget(ThemedLabel(self, "Шрифт логов (8-20):", anim_card, font_spec=("Segoe UI", 12, "bold"), text_color=("#1a1a1a", "#dce4ee")))
        log_font_row.addStretch()

        def validate_log_font():
            val = re.sub(r'[^0-9]', '', self.log_font_size_var.get())
            f_size = max(8, min(20, int(val))) if val else 12
            self.log_font_size_var.set(str(f_size))

        self.log_font_entry = StyledEntry(self, self.log_font_size_var, parent=anim_card, width=62, height=30, corner_radius=8, on_focus_out=validate_log_font)
        self.log_font_entry.setToolTip("Размер шрифта во вкладке «Логи» (от 8 до 20)")
        log_font_row.addWidget(self.log_font_entry)
        anim_lay.addLayout(log_font_row)
        anim_lay.addStretch(1)

        self.theme_reset_btn = StyledButton(
            self, text="Сбросить тему по умолчанию", command=self._reset_theme_only, parent=anim_card,
            fg_color="transparent", hover_color="@surface_hover", text_color="#888894",
            border_width=1, border_color="@border", height=32, corner_radius=8, font_spec=("Segoe UI", 11, "bold")
        )
        self.theme_reset_btn.setProperty("wgo_neutral", True)
        self.theme_reset_btn.setToolTip("Вернуть стандартную тему, цвета и убрать фоновую картинку")
        anim_lay.addWidget(self.theme_reset_btn)
        app_row.addWidget(anim_card, 2)

        pa_lay.addLayout(app_row, 1)
        self.settings_pages_stack.addWidget(p_app)

        p_sys = QWidget(self.settings_pages_stack)
        p_sys.setStyleSheet("background: transparent;")
        ps_lay = QVBoxLayout(p_sys)
        ps_lay.setContentsMargins(0, 0, 0, 0)
        ps_lay.setSpacing(14)

        self.tools_frame, tools_lay = self._make_settings_card(p_sys, "Инструменты")
        t_row = QHBoxLayout()
        t_row.setSpacing(10)
        self.clear_cache_btn = StyledButton(
            self, text="ОЧИСТИТЬ КЭШ DISCORD", command=self.clear_discord_cache, parent=self.tools_frame,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#ffdbdb", "#2b1010"),
            border_width=2, border_color="#e63946", text_color="#e63946", height=38, corner_radius=10
        )
        self.clear_cache_btn.setToolTip("Удаляет кэш клиента Discord (помогает при зависании загрузки чатов и аватарок)")
        t_row.addWidget(self.clear_cache_btn, 1)
        self.clear_hosts_btn = StyledButton(
            self, text="ОЧИСТИТЬ HOSTS", command=lambda: threading.Thread(target=self.manage_hosts, args=(False,), daemon=True).start(), parent=self.tools_frame,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#ffdbdb", "#2b1010"),
            border_width=2, border_color="#e63946", text_color="#e63946", height=38, corner_radius=10
        )
        self.clear_hosts_btn.setToolTip("Удаляет блок записей WGo из системного файла hosts и сбрасывает DNS-кэш")
        t_row.addWidget(self.clear_hosts_btn, 1)
        self.open_config_dir_btn = StyledButton(
            self, text="ПАПКА КОНФИГА", command=lambda: os.startfile(wgo_dir), parent=self.tools_frame,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#e6e6ec", "#1a1a22"),
            border_width=2, border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color), height=38, corner_radius=10
        )
        self.open_config_dir_btn.setToolTip("Открыть папку %LOCALAPPDATA%\\WGo с конфигом, статистикой и логами")
        t_row.addWidget(self.open_config_dir_btn, 1)
        tools_lay.addLayout(t_row)
        ps_lay.addWidget(self.tools_frame)

        self.dev_frame, dev_lay = self._make_settings_card(p_sys, "Для разработчиков")
        warn_box = RoundedFrame(self, self.dev_frame, fg_color=("#ffeaea", "#211111"), border_color=("#ff9999", "#5c1f1f"), border_width=1, corner_radius=12)
        wb_lay = QVBoxLayout(warn_box)
        wb_lay.setContentsMargins(14, 10, 14, 10)
        wb_lay.addWidget(ThemedLabel(
            self, "ТОЛЬКО ДЛЯ ОТЛАДКИ И РАЗРАБОТКИ: не включайте при обычном использовании.",
            warn_box, font_spec=("Segoe UI", 12, "bold"), text_color=("#cc2929", "#ff5252"), wrap=True
        ))
        dev_lay.addWidget(warn_box)

        dev_bot = QHBoxLayout()
        dev_bot.setSpacing(14)
        dev_sw_col = QVBoxLayout()
        dev_sw_col.setSpacing(6)
        sw_dev = self._add_setting_switch(self.dev_frame, dev_sw_col, "Режим разработчика (Debug)", self.dev_mode_var, pad_top=2, pad_bottom=2, font_size=13)
        sw_dev.setToolTip("Выводит подробный вывод stdout/stderr в окно логов и открывает консоль при обновлении")
        sw_logs = self._add_setting_switch(self.dev_frame, dev_sw_col, "Сохранять логи в файл (wgo.log)", self.save_logs_var, pad_top=2, pad_bottom=2, font_size=13)
        sw_logs.setToolTip("Записывает все события WGo в файл wgo.log для отправки при поиске багов")
        dev_bot.addLayout(dev_sw_col, 1)
        self.open_log_file_btn = StyledButton(
            self, text="ОТКРЫТЬ ФАЙЛ ЛОГОВ", command=self.open_log_file, parent=self.dev_frame,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#e6e6ec", "#1a1a22"),
            border_width=2, border_color=self.temp_accent_color, text_color=("#18181b", self.temp_accent_color),
            width=196, height=36, corner_radius=10
        )
        self.open_log_file_btn.setToolTip("Открыть файл wgo.log в текстовом редакторе")
        dev_bot.addWidget(self.open_log_file_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        dev_lay.addLayout(dev_bot)
        ps_lay.addWidget(self.dev_frame)
        ps_lay.addStretch(1)
        self.settings_pages_stack.addWidget(p_sys)

        sw_lay.addWidget(self.settings_pages_stack, 1)

        action_bar = RoundedFrame(self, self.settings_window, fg_color=("#e9e9ed", "#0c0c0e"), border_color=("#d4d4dc", "#1c1c21"), border_width=1, corner_radius=14)
        ab_lay = QHBoxLayout(action_bar)
        ab_lay.setContentsMargins(12, 10, 12, 10)
        ab_lay.setSpacing(12)

        self._reset_confirm_pending = False
        self.reset_settings_btn = StyledButton(
            self, text="СБРОСИТЬ НАСТРОЙКИ", command=self._confirm_reset_settings, parent=action_bar,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", hover_color=("#ffdbdb", "#2b1010"),
            border_width=2, border_color="#e63946", text_color="#e63946", width=182, height=36, corner_radius=10
        )
        self.reset_settings_btn.hide()
        ab_lay.addWidget(self.reset_settings_btn)
        ab_lay.addStretch(1)

        self.unsaved_badge_lbl = ThemedLabel(
            self, "● Есть несохраненные изменения", action_bar,
            font_spec=("Segoe UI", 12, "bold"), text_color="#ff4d5a"
        )
        self.unsaved_badge_lbl.hide()
        ab_lay.addWidget(self.unsaved_badge_lbl)

        self.save_settings_btn = StyledButton(
            self, text="СОХРАНИТЬ ИЗМЕНЕНИЯ", command=self.manual_save, parent=action_bar,
            font_spec=("Segoe UI", 12, "bold"), fg_color="transparent", border_width=2,
            border_color=self.temp_accent_color, hover_color=("#e8e8e8", "#1a1a20"),
            text_color=("#18181b", self.temp_accent_color), width=196, height=36, corner_radius=10
        )
        ab_lay.addWidget(self.save_settings_btn)
        sw_lay.addWidget(action_bar)

        self._warning_visible = False
        for v in self.settings_map.values():
            v.trace_add("write", self.check_settings_changes)

        self.settings_slot_lay.addWidget(self.settings_window)
        self.apply_accent_color(self.temp_accent_color)
        self._sync_theme_editor_ui()
        self.update_sub_settings_state()
        self.update_update_settings_state()

    def _get_current_tg_link(self):
        raw_secret = ""
        if self.tg_proxy_active:
            try:
                pc, _ = _get_proxy_modules()
                raw_secret = (pc.secret or "").strip().lower()
            except Exception:
                pass
        if not raw_secret:
            raw_secret = str(self.config.get("tg_secret", "")).strip().lower()
        if raw_secret.startswith(("dd", "ee")) and len(raw_secret) >= 34:
            raw_secret = raw_secret[2:34]
        if len(raw_secret) != 32:
            return ""
        port = self.get_tg_port()
        return f"tg://proxy?server=127.0.0.1&port={port}&secret=dd{raw_secret}"

    def _refresh_tg_link_display(self):
        link = self._get_current_tg_link()
        if hasattr(self, "tg_link_var") and self.tg_link_var:
            self.tg_link_var.set(link if link else "Запустите прокси или нажмите «Сбросить секрет»")
            if hasattr(self, "tg_link_entry") and self.tg_link_entry:
                self.tg_link_entry.setCursorPosition(0)
        if hasattr(self, "tg_addr_label") and self.tg_addr_label:
            self.tg_addr_label.configure(text=f"127.0.0.1:{self.get_tg_port()}")
        if hasattr(self, "btn_link_tg") and self.btn_link_tg:
            self.btn_link_tg.configure(text_color="#00d4ff" if self.tg_running else "#555555")
        if hasattr(self, "btn_copy_tg_home") and self.btn_copy_tg_home:
            self.btn_copy_tg_home.configure(text_color="#555555")

    def copy_tg_link(self):
        link = self._get_current_tg_link()
        if not link:
            self.log("Сначала запустите прокси или сгенерируйте секрет!", tag="error")
            return
        QApplication.clipboard().setText(link)
        self.log("Ссылка MTProto скопирована в буфер обмена")
        if hasattr(self, "btn_copy_tg_home") and self.btn_copy_tg_home:
            self.btn_copy_tg_home.configure(text="Скопировано!")
            QTimer.singleShot(1200, lambda: self.btn_copy_tg_home.configure(text="Скопировать") if self._alive and hasattr(self, "btn_copy_tg_home") and self.btn_copy_tg_home else None)

    def reset_tg_secret(self):
        import secrets
        new_secret = secrets.token_hex(16)
        self.config["tg_secret"] = new_secret
        self.save_config()
        if self.tg_running:
            self.tg_restart_needed = True
            self._last_ui_states = None
            self.update_ui()
            self.log("Постоянный секрет MTProto сброшен, требуется перезапуск прокси", tag="warn")
        else:
            self.log("Постоянный секрет MTProto обновлен")
        self._refresh_tg_link_display()

    def _confirm_reset_settings(self):
        if not getattr(self, "_reset_confirm_pending", False):
            self._reset_confirm_pending = True
            self.reset_settings_btn.configure(
                text="ТОЧНО СБРОСИТЬ?", fg_color="#e63946", hover_color="#c82333",
                border_color="#e63946", text_color="#ffffff"
            )
            def revert():
                if getattr(self, "_reset_confirm_pending", False):
                    self._reset_confirm_pending = False
                    if hasattr(self, "reset_settings_btn") and self.reset_settings_btn:
                        self.reset_settings_btn.configure(
                            text="СБРОСИТЬ НАСТРОЙКИ", fg_color="transparent",
                            hover_color=("#ffdbdb", "#2b1010"), border_color="#e63946", text_color="#e63946"
                        )
            QTimer.singleShot(4000, revert)
            return
        self._reset_confirm_pending = False
        self.reset_settings_btn.configure(
            text="СБРОСИТЬ НАСТРОЙКИ", fg_color="transparent",
            hover_color=("#ffdbdb", "#2b1010"), border_color="#e63946", text_color="#e63946"
        )
        self.reset_settings()

    def reset_settings(self):
        self.temp_accent_color = "#0ea5e9"
        self.temp_theme_preset = "system"
        self.temp_theme_colors = {}
        self.temp_bg_image = ""
        self.temp_bg_dim = 72
        self._load_wallpaper("")
        methods_list = list(self.methods.keys()) if self.methods else ["Нет методов"]

        for key, var in self.settings_map.items():
            if key == "auto_dpi_method_idx":
                var.set(methods_list[0])
            elif key in ("minimize_action", "close_action"):
                var.set(self._win_action_to_ru[self.default_config[key]])
            elif key == "dev_mode":
                var.set(False)
            else:
                var.set(self.default_config[key])
        self.config["theme_preset"] = "system"
        self.config["theme_colors"] = {}
        self.config["theme_bg_image"] = ""
        self.config["theme_bg_dim"] = 72
        self.config["accent_color"] = "#0ea5e9"
        self.change_theme("System")
        self._set_update_btn_visible(True)

        self.apply_accent_color(self.temp_accent_color)
        self._rebuild_theme_presets_strip()
        self._sync_theme_editor_ui()
        self.update_sub_settings_state()
        self.save_config()
        self.check_settings_changes()

    def load_config(self):
        if os.path.exists(config_file):
            try:
                with open(config_file, "r", encoding="utf-8") as f:
                    loaded_data = json.load(f)
                    combined = self.default_config.copy()
                    combined.update(loaded_data)
                    return combined
            except Exception:
                return self.default_config.copy()
        fresh = self.default_config.copy()
        fresh["theme"] = "System"
        fresh["theme_preset"] = "system"
        fresh["accent_color"] = random.choice(FIRST_RUN_ACCENTS)
        try:
            os.makedirs(os.path.dirname(config_file), exist_ok=True)
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(fresh, f, ensure_ascii=False, indent=4)
        except Exception:
            pass
        return fresh

    def save_config(self, *args):
        methods_list = list(self.methods.keys())
        current_method = self.method_var.get()
        self.config["last_method_idx"] = methods_list.index(current_method) if current_method in methods_list else 0
        self.config["last_method_name"] = current_method if current_method in methods_list else ""

        for key, var in self.settings_map.items():
            val = var.get()
            if key == "auto_dpi_method_idx":
                val = methods_list.index(val) if val in methods_list else 0
            elif key in ("minimize_action", "close_action"):
                val = self._win_action_from_ru.get(val, self.default_config[key])
                if key == "minimize_action":
                    self.config["minimize_to_tray"] = (val == "tray")
            elif key == "update_check_interval":
                try:
                    num = int(re.sub(r'[^0-9]', '', str(val)))
                    val = max(30, min(3600, num))
                except Exception:
                    val = 60
                self.update_interval_var.set(str(val))
            elif key == "log_font_size":
                try:
                    num = int(re.sub(r'[^0-9]', '', str(val)))
                    val = max(8, min(20, num))
                except Exception:
                    val = 12
                var.set(str(val))
                val = str(val)
            elif key in ("game_ports_start", "game_ports_end", "tg_port"):
                default_p = 1443 if key == "tg_port" else (50000 if key == "game_ports_start" else 65535)
                try:
                    num = int(re.sub(r'[^0-9]', '', str(val)))
                    val = max(1, min(65535, num))
                except Exception:
                    val = default_p
                var.set(str(val))
                val = str(val)
            self.config[key] = val
        try:
            with open(config_file, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    def show_unsaved_warning(self, show=True):
        self._warning_visible = bool(show)
        if hasattr(self, "unsaved_badge_lbl") and self.unsaved_badge_lbl:
            self.unsaved_badge_lbl.setVisible(bool(show))

    def scroll_to_save(self):
        return

    def check_settings_changes(self, *args):
        if self.settings_window is None:
            return
        changed = False
        methods_list = list(self.methods.keys())
        for key, var in self.settings_map.items():
            cur_val = var.get()
            saved_val = self.config.get(key, self.default_config.get(key))
            if key == "auto_dpi_method_idx":
                saved_idx = int(saved_val) if saved_val is not None else 0
                expected_name = methods_list[saved_idx] if 0 <= saved_idx < len(methods_list) else ""
                if cur_val != expected_name:
                    changed = True
                    break
            elif key in ("minimize_action", "close_action"):
                cur_code = self._win_action_from_ru.get(cur_val, self.default_config[key])
                if cur_code != saved_val:
                    changed = True
                    break
            elif key == "update_check_interval":
                try:
                    digits = re.sub(r'[^0-9]', '', str(cur_val))
                    c_num = int(digits) if digits else 60
                    s_num = int(saved_val) if saved_val is not None else 60
                    if c_num != s_num:
                        changed = True
                        break
                except Exception:
                    pass
            elif key in ("game_ports_start", "game_ports_end", "tg_port", "log_font_size"):
                if str(cur_val) != str(saved_val):
                    changed = True
                    break
            else:
                if cur_val != saved_val:
                    changed = True
                    break

        if self.temp_accent_color != self.config.get("accent_color", "#0ea5e9"):
            changed = True
        if self.temp_theme_preset != self.config.get("theme_preset", "system"):
            changed = True
        saved_tc = self.config.get("theme_colors") or {}
        if self.temp_theme_colors != saved_tc:
            changed = True
        if self.temp_bg_image != str(self.config.get("theme_bg_image", "") or ""):
            changed = True
        try:
            saved_dim = int(self.config.get("theme_bg_dim", 72))
        except Exception:
            saved_dim = 72
        if int(self.temp_bg_dim) != saved_dim:
            changed = True
        self.show_unsaved_warning(changed)

    def manual_save(self):
        selected_theme_en = "System" if self.temp_theme_preset == "system" else ("Dark" if self.is_dark() else "Light")

        winws_changed = (
            self.config.get("game_filter") != self.game_filter_var.get()
            or str(self.config.get("game_ports_start")) != self.game_ports_start_var.get()
            or str(self.config.get("game_ports_end")) != self.game_ports_end_var.get()
        )
        tg_port_changed = str(self.config.get("tg_port", "1443")) != re.sub(r'[^0-9]', '', self.tg_port_var.get())
        was_upd_disabled = bool(self.config.get("disable_updates", False))
        save_logs_was_off = not bool(self.config.get("save_logs", False))
        save_logs_now_on = bool(self.save_logs_var.get())

        self.config["theme"] = selected_theme_en
        self.config["theme_preset"] = self.temp_theme_preset
        self.config["theme_colors"] = dict(self.temp_theme_colors)
        self.config["theme_bg_image"] = self.temp_bg_image
        self.config["theme_bg_dim"] = int(self.temp_bg_dim)
        self.config["accent_color"] = self.temp_accent_color

        self.save_config()
        if save_logs_was_off and save_logs_now_on:
            self._write_log_session_header()
            self._flush_session_logs_to_file()
            self.log(f"Запись логов в файл включена ({log_file})")
        if hasattr(self, "log_box") and self.log_box:
            self.log_box.setFont(make_font("Consolas", int(self.config.get("log_font_size", 12))))

        if winws_changed and self.winws_running:
            self.winws_restart_needed = True
            self.log("Параметры winws изменены, требуется перезапуск", tag="error")
            self._last_ui_states = None
            self.update_ui()

        if hasattr(self, "tg_addr_label") and self.tg_addr_label:
            self.tg_addr_label.configure(text=f"127.0.0.1:{self.get_tg_port()}")
        if tg_port_changed and self.tg_running:
            self.tg_restart_needed = True
            self.log(f"Порт MTProto изменен на {self.config['tg_port']}, требуется перезапуск прокси", tag="warn")
            self._last_ui_states = None
            self.update_ui()

        self._set_update_btn_visible(not self.disable_updates_var.get())

        self.set_autostart(self.config["autostart"])
        self.change_theme(selected_theme_en)
        self.apply_accent_color(self.config["accent_color"])
        self.update_sub_settings_state()

        if was_upd_disabled and not self.disable_updates_var.get() and not getattr(self, "has_update", False):
            threading.Thread(target=self.force_update_check, daemon=True).start()

        acc = self.config["accent_color"]
        c_acc = acc.lstrip('#')
        r_tgt, g_tgt, b_tgt = [int(c_acc[i:i + 2], 16) for i in (0, 2, 4)] if len(c_acc) == 6 else (64, 128, 128)
        r_start, g_start, b_start = (46, 184, 46)

        self.log("Настройки успешно сохранены!")
        self.save_settings_btn.configure(text="СОХРАНЕНО", fg_color="#2eb82e", border_color="#2eb82e", hover_color="#259b25", text_color="#ffffff")
        self.show_unsaved_warning(False)

        def fade_step(step_n, total_steps=16):
            if not (self.settings_window and hasattr(self, 'save_settings_btn') and self.save_settings_btn):
                return
            prog = step_n / total_steps
            smooth = prog * prog * (3 - 2 * prog)
            r = int(r_start + (r_tgt - r_start) * smooth)
            g = int(g_start + (g_tgt - g_start) * smooth)
            b = int(b_start + (b_tgt - b_start) * smooth)
            cur_hex = f"#{r:02x}{g:02x}{b:02x}"
            self.save_settings_btn.configure(border_color=cur_hex)
            if step_n < total_steps:
                QTimer.singleShot(14, lambda: fade_step(step_n + 1, total_steps))
            else:
                self.save_settings_btn.configure(
                    text="СОХРАНИТЬ ИЗМЕНЕНИЯ",
                    fg_color="transparent",
                    border_color=acc,
                    text_color=("#18181b", acc),
                    hover_color=("#e8e8e8", "#1a1a20")
                )

        def switch_to_outline():
            if self.settings_window and hasattr(self, 'save_settings_btn') and self.save_settings_btn:
                self.save_settings_btn.configure(fg_color="transparent", text_color=("#18181b", acc), hover_color=("#e8e8e8", "#1a1a20"))
                fade_step(1)

        QTimer.singleShot(900, switch_to_outline)

    def clear_discord_cache(self):
        if hasattr(self, "clear_cache_btn") and self.clear_cache_btn:
            self.clear_cache_btn.configure(state="disabled", text="ОЧИСТКА...")

        def _worker():
            import shutil
            try:
                subprocess.run(["taskkill", "/F", "/IM", "Discord.exe"], capture_output=True, creationflags=0x08000000)
                appdata = os.environ.get('APPDATA', '')
                if appdata:
                    discord_dir = os.path.join(appdata, 'discord')
                    for d in ['Cache', 'Code Cache', 'GPUCache', 'DawnCache']:
                        path = os.path.join(discord_dir, d)
                        if os.path.exists(path):
                            try:
                                shutil.rmtree(path)
                            except Exception:
                                pass
                self.after(0, lambda: self.log("Кэш Discord успешно очищен"))
            except Exception as e:
                self.after(0, lambda err=e: self.log(f"Ошибка очистки кэша Discord: {err}", tag="error"))
            finally:
                def _restore():
                    if hasattr(self, "clear_cache_btn") and self.clear_cache_btn:
                        self.clear_cache_btn.configure(state="normal", text="ОЧИСТИТЬ КЭШ DISCORD")
                self.after(0, _restore)

        threading.Thread(target=_worker, daemon=True).start()

    def update_sub_settings_state(self, *args):
        auto_on = self.autostart_var.get()
        state = "normal" if auto_on else "disabled"
        cb_txt = ("#1a1a1a", "#ffffff") if auto_on else ("#a0a0a0", "#444444")
        if hasattr(self, 'proxy_check') and self.proxy_check:
            self.proxy_check.configure(state=state, text_color=cb_txt)
            self.dpi_check.configure(state=state, text_color=cb_txt)

        if hasattr(self, 'auto_method_menu') and self.auto_method_menu:
            dpi_sub_on = auto_on and self.auto_dpi_var.get()
            self.auto_method_menu.configure(
                state="normal" if dpi_sub_on else "disabled",
                text_color=("#1a1a1a", "#ffffff") if dpi_sub_on else ("#a0a0a0", "#444444"),
                button_color=self.temp_accent_color if dpi_sub_on else ("#c0c0c0", "#262626")
            )

        if hasattr(self, 'port_start_entry') and self.port_start_entry:
            gf_on = self.game_filter_var.get()
            ports_state = "normal" if gf_on else "disabled"
            lbl_color = "#888888" if gf_on else ("#b5b5b5", "#3a3a3a")
            ent_txt = ("#1a1a1a", "#ffffff") if gf_on else ("#a0a0a0", "#444444")
            self.port_start_entry.configure(state=ports_state, text_color=ent_txt)
            self.port_end_entry.configure(state=ports_state, text_color=ent_txt)
            if hasattr(self, 'game_ports_lbl'):
                self.game_ports_lbl.configure(text_color=lbl_color)
            if hasattr(self, 'game_ports_dash'):
                self.game_ports_dash.configure(text_color=lbl_color)
        self._refresh_trees()

    def set_random_method(self):
        if self.methods:
            choice = random.choice(list(self.methods.keys()))
            self.method_var.set(choice)
            self.log(f"Случайный обход DPI: {choice}")
            self.save_config()
            if self.winws_running:
                self.toggle_winws(force_start=True)

    def get_game_filter(self):
        if self.game_filter_var.get():
            start = self.game_ports_start_var.get() or "50000"
            end = self.game_ports_end_var.get() or "65535"
            return f"{start}-{end}"
        return "12"

    def _get_methods_mtime_key(self):
        m1 = (os.path.getmtime(methods_file), os.path.getsize(methods_file)) if os.path.exists(methods_file) else (0, 0)
        m2 = (os.path.getmtime(custom_methods_file), os.path.getsize(custom_methods_file)) if os.path.exists(custom_methods_file) else (0, 0)
        return (m1, m2)

    def _get_method_dropdown_values(self):
        sys_keys = list(getattr(self, "builtin_methods", {}).keys())
        cust_keys = [k for k in getattr(self, "custom_methods", {}).keys() if k not in getattr(self, "builtin_methods", {})]
        if sys_keys and cust_keys:
            return [("__section__", "СИСТЕМНЫЕ")] + sys_keys + [("__section__", "МОИ МЕТОДЫ")] + cust_keys
        if sys_keys:
            return sys_keys
        if cust_keys:
            return [("__section__", "МОИ МЕТОДЫ")] + cust_keys
        return ["Нет методов"]

    def load_methods(self):
        from bin.wgo.method_engine import load_methods_file
        self.builtin_methods = load_methods_file(methods_file)
        self.custom_methods = load_methods_file(custom_methods_file)
        self.methods = {}
        for k, v in self.builtin_methods.items():
            self.methods[k] = v
        for k, v in self.custom_methods.items():
            if k not in self.methods:
                self.methods[k] = v
        self.last_methods_mtime = self._get_methods_mtime_key()

    def _write_log_session_header(self):
        try:
            with self._log_file_lock:
                if os.path.exists(log_file) and os.path.getsize(log_file) > 2097152:
                    with open(log_file, "rb") as rf:
                        rf.seek(-1048576, os.SEEK_END)
                        tail = rf.read()
                    nl = tail.find(b"\n")
                    if nl != -1:
                        tail = tail[nl + 1:]
                    with open(log_file, "wb") as wf:
                        wf.write(tail)
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(f"\n=== WGo v{CURRENT_VERSION} ({time.strftime('%Y-%m-%d %H:%M:%S')}) ===\n")
        except Exception:
            pass

    def _append_log_file(self, t_str, text):
        if not self.config.get("save_logs", False):
            return
        try:
            with self._log_file_lock:
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(f"[{time.strftime('%Y-%m-%d')} {t_str}] {text}\n")
        except Exception:
            pass

    def _flush_session_logs_to_file(self):
        try:
            with self._log_file_lock:
                with open(log_file, "a", encoding="utf-8") as f:
                    today = time.strftime('%Y-%m-%d')
                    for t_str, msg, _ in getattr(self, "_log_entries", []):
                        f.write(f"[{today} {t_str}] {msg}\n")
        except Exception:
            pass

    def open_log_file(self):
        try:
            if not os.path.exists(log_file):
                self._write_log_session_header()
                self._flush_session_logs_to_file()
            os.startfile(log_file)
            self.log("Открыт файл логов: wgo.log")
        except Exception as e:
            self.log(f"Ошибка открытия wgo.log: {e}", tag="error")

    def log(self, text, tag=None):
        t = time.strftime("%H:%M:%S")
        if _sys_stdout:
            _sys_stdout.write(f"[{t}] [LOG] {text}\n")
        self._append_log_file(t, text)
        if tag is None:
            lower = text.lower()
            if any(w in lower for w in ["ошибк", "сбой", "error", "fail", "отказано", "внимание"]):
                tag = "warn" if "внимание" in lower else "error"
            elif any(w in lower for w in ["успеш", "запущен", "в сети", "готово", "выбран"]):
                tag = "success"
            elif any(w in lower for w in ["останов", "тест"]):
                tag = "warn"
            elif any(w in lower for w in ["mtproto", "telegram", "dpi", "версия", "список"]):
                tag = "info"
            else:
                tag = "default"

        self._log_entries.append((t, text, tag))
        if len(self._log_entries) > 1500:
            self._log_entries = self._log_entries[-1200:]

        cursor = self.log_box.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        fmt_time = QTextCharFormat()
        fmt_time.setForeground(QColor(self.tc(self._log_tag_colors["time"])))
        cursor.insertText(f"[{t}] ", fmt_time)

        fmt_msg = QTextCharFormat()
        fmt_msg.setForeground(QColor(self.tc(self._log_tag_colors.get(tag, ("#27272a", "#cccccc")))))
        cursor.insertText(f"{text}\n", fmt_msg)

        doc = self.log_box.document()
        if doc.blockCount() > 1500:
            trim_cursor = QTextCursor(doc)
            trim_cursor.movePosition(QTextCursor.MoveOperation.Start)
            trim_cursor.movePosition(QTextCursor.MoveOperation.Down, QTextCursor.MoveMode.KeepAnchor, doc.blockCount() - 1200)
            trim_cursor.removeSelectedText()

        self.log_box.setTextCursor(cursor)
        self.log_box.ensureCursorVisible()

    def _recolor_logs(self):
        if not hasattr(self, "log_box") or not self.log_box or not getattr(self, "_log_entries", None):
            return
        self.log_box.clear()
        cursor = self.log_box.textCursor()
        fmt_time = QTextCharFormat()
        fmt_time.setForeground(QColor(self.tc(self._log_tag_colors["time"])))
        for t, text, tag in self._log_entries:
            cursor.insertText(f"[{t}] ", fmt_time)
            fmt_msg = QTextCharFormat()
            fmt_msg.setForeground(QColor(self.tc(self._log_tag_colors.get(tag, ("#27272a", "#cccccc")))))
            cursor.insertText(f"{text}\n", fmt_msg)
        self.log_box.setTextCursor(cursor)
        self.log_box.ensureCursorVisible()

    def manage_hosts(self, enable=True):
        start_marker = "# --- WGo START ---"
        end_marker = "# --- WGo END ---"

        def strip_wgo_block(text):
            cleaned = []
            in_block = False
            for line in text.splitlines():
                stripped = line.strip()
                if stripped == start_marker:
                    in_block = True
                    continue
                if in_block:
                    if stripped == end_marker:
                        in_block = False
                    continue
                cleaned.append(line)
            return cleaned

        try:
            if enable:
                if not os.path.exists(custom_hosts_path):
                    return
                with open(custom_hosts_path, "r", encoding="utf-8", errors="ignore") as f:
                    custom_hosts = [line.strip() for line in f.read().splitlines() if line.strip() and not line.strip().startswith("#")]
                if not custom_hosts:
                    return
                content = ""
                if os.path.exists(hosts_path):
                    with open(hosts_path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                cleaned = strip_wgo_block(content)
                while cleaned and not cleaned[-1].strip():
                    cleaned.pop()
                if cleaned:
                    cleaned.append("")
                cleaned.append(start_marker)
                cleaned.extend(custom_hosts)
                cleaned.append(end_marker)
                with open(hosts_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(cleaned) + "\n")
                subprocess.run(["ipconfig", "/flushdns"], capture_output=True, creationflags=0x08000000)
                self.after(0, lambda n=len(custom_hosts): self.log(f"Применено записей в системный hosts: {n}"))
            else:
                if not os.path.exists(hosts_path):
                    return
                with open(hosts_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                cleaned = strip_wgo_block(content)
                while cleaned and not cleaned[-1].strip():
                    cleaned.pop()
                with open(hosts_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(cleaned) + ("\n" if cleaned else ""))
                subprocess.run(["ipconfig", "/flushdns"], capture_output=True, creationflags=0x08000000)
                self.after(0, lambda: self.log("Системный hosts очищен от записей обхода"))
        except Exception as e:
            self.after(0, lambda err=e: self.log(f"Ошибка hosts: {err}", tag="error"))

    def stop_winws_service(self):
        self._stopping_winws = True
        if hasattr(self, 'dpi_process') and self.dpi_process:
            try:
                self.dpi_process.kill()
            except Exception:
                pass
            self.dpi_process = None

        if self._app_tracker and self._app_tracker.is_running():
            self.after(0, self._stop_app_tracker)
            try:
                self._app_tracker.stop()
            except Exception:
                pass
        subprocess.run(["taskkill", "/F", "/T", "/IM", "winws.exe"], capture_output=True, creationflags=0x08000000)

        t_start = time.time()
        while time.time() - t_start < 1.5:
            found = False
            for proc in psutil.process_iter(['name']):
                try:
                    if (proc.info.get('name') or '').lower() == 'winws.exe':
                        proc.kill()
                        found = True
                except Exception:
                    pass
            if not found:
                break
            time.sleep(0.05)

        services_to_stop = ["WinDivert", "WinDivert14", "monkey"]
        try:
            svc_root = r"SYSTEM\CurrentControlSet\Services"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, svc_root) as key:
                num_subkeys = winreg.QueryInfoKey(key)[0]
                for i in range(num_subkeys):
                    try:
                        svc_name = winreg.EnumKey(key, i)
                        if any(k in svc_name.lower() for k in ("windivert", "monkey", "winws")) and svc_name not in services_to_stop:
                            services_to_stop.append(svc_name)
                    except Exception:
                        pass
        except Exception:
            pass

        for svc_name in services_to_stop:
            subprocess.run(["sc", "stop", svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "delete", svc_name], capture_output=True, creationflags=0x08000000)

        time.sleep(0.35)

    def restart_winws(self):
        self.winws_restart_needed = False
        self.toggle_winws(force_start=True)

    def toggle_winws(self, force_start=False):
        if getattr(self, "_winws_busy", False):
            return
        self._winws_busy = True
        self.winws_restart_needed = False
        should_start = bool(force_start or not self.winws_running)
        self._winws_busy_action = "start" if should_start else "stop"
        self._stopping_winws = True
        m_name = self.method_var.get()
        raw_args = self.methods.get(m_name, "")
        game_filter = self.get_game_filter()
        self.update_ui()

        def _worker():
            try:
                if should_start:
                    self.stop_winws_service()
                    prepared = raw_args.replace("%CUSTOM_PARAMS%", "")
                    prepared = prepared.replace("%BIN%", bin_path + os.sep).replace("%LISTS%", lists_path + os.sep).replace("%GameFilter%", game_filter)
                    try:
                        exe_full = os.path.join(bin_path, "winws.exe")
                        self.dpi_process = subprocess.Popen(
                            f'"{exe_full}" {prepared}',
                            shell=False,
                            creationflags=0x08000000,
                            cwd=bin_path,
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL
                        )
                        time.sleep(0.6)
                        if self.dpi_process.poll() is not None:
                            rc = self.dpi_process.returncode
                            self.dpi_process = None
                            self.winws_running = False
                            self.after(0, lambda code=rc: self.log(f"Сбой запуска winws (код {code})", tag="error"))
                        else:
                            self.stats["dpi_starts"] += 1
                            save_stats(self.stats)
                            self.winws_running = True
                            self.after(0, lambda n=m_name: self.log(f"Запущен обход DPI: {n}"))
                            self.manage_hosts(True)
                    except Exception as e:
                        self.dpi_process = None
                        self.winws_running = False
                        self.after(0, lambda err=e: self.log(f"Ошибка: {err}", tag="error"))
                else:
                    self.stop_winws_service()
                    self.winws_running = False
                    self.manage_hosts(False)
                    self.after(0, lambda: self.log("Обход DPI остановлен"))
            finally:
                self._stopping_winws = False
                self._winws_busy = False
                self._winws_busy_action = None
                self.force_proc_scan = True
                self.after(0, self.update_ui)

        threading.Thread(target=_worker, daemon=True).start()

    def toggle_tg(self):
        if not self.tg_proxy_active:
            import asyncio
            import secrets
            proxy_config, _run = _get_proxy_modules()
            is_fixed = self.fixed_tg_secret_var.get()
            saved_secret = self.config.get("tg_secret", "").strip().lower()
            if saved_secret.startswith(("dd", "ee")) and len(saved_secret) >= 34:
                saved_secret = saved_secret[2:34]

            if is_fixed and len(saved_secret) == 32:
                proxy_config.secret = saved_secret
            else:
                new_secret = secrets.token_hex(16)
                proxy_config.secret = new_secret
                if is_fixed:
                    self.config["tg_secret"] = new_secret
                    self.save_config()

            self.tg_restart_needed = False
            old_t = getattr(self, "tg_thread", None)
            if old_t is not None and old_t.is_alive():
                old_t.join(timeout=2.0)
            target_port = self.get_tg_port()
            if self.is_port_busy(target_port):
                self.port_occupied = True
                self.log(f"Ошибка запуска MTProto: порт {target_port} уже занят!", tag="error")
                self.update_ui()
                return
            proxy_config.port = target_port
            stop_ev_thread = threading.Event()
            self.proxy_stop_event = stop_ev_thread

            def wrapper():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                stop_ev = asyncio.Event()

                async def watch_stop():
                    while not stop_ev_thread.is_set():
                        await asyncio.sleep(0.2)
                    stop_ev.set()

                async def main_task():
                    watcher = asyncio.create_task(watch_stop())
                    try:
                        await _run(stop_ev)
                    except asyncio.CancelledError:
                        pass
                    finally:
                        if not watcher.done():
                            watcher.cancel()
                            try:
                                await watcher
                            except BaseException:
                                pass

                try:
                    loop.run_until_complete(main_task())
                except Exception:
                    pass
                finally:
                    try:
                        pending = asyncio.all_tasks(loop)
                        for task in pending:
                            task.cancel()
                        if pending:
                            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                    except Exception:
                        pass
                    loop.close()

            self.tg_thread = threading.Thread(target=wrapper, daemon=True)
            self.tg_thread.start()
            self.tg_proxy_active = True
            self.tg_running = True
            self.stats["tg_starts"] += 1
            save_stats(self.stats)
            self.log(f"MTProto запущен (порт {target_port})")
            self._refresh_tg_link_display()
            self.update_ui()
        else:
            self.tg_restart_needed = False
            if hasattr(self, 'proxy_stop_event'):
                self.proxy_stop_event.set()
            self.tg_proxy_active = False
            self.tg_running = False
            self.log("MTProto остановлен")
            self.update_ui()

    def open_tg_link(self):
        tg_url = self._get_current_tg_link()
        if not tg_url:
            self.log("Сначала запустите прокси Telegram или сгенерируйте ключ!", tag="error")
            return
        try:
            _open_url(tg_url)
            if not self.tg_proxy_active:
                self.log("Ссылка прокси открыта в Telegram (запустите прокси для подключения)")
        except Exception as e:
            self.log(f"Не удалось открыть ссылку: {e}", tag="error")

    def ping_checker(self):
        import socket
        import ssl
        dc_ips = ['149.154.175.50', '149.154.167.51', '149.154.175.100', '149.154.167.91', '149.154.171.5', '91.105.192.100']
        _ping_fn = None
        _ping_checked = False
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE
        _idle_shown = False
        while self._alive:
            if self.tg_running:
                _idle_shown = False
                if not _ping_checked:
                    _ping_checked = True
                    try:
                        from pythonping import ping as _ping_fn
                    except ImportError:
                        _ping_fn = None
                pings = []
                for ip in dc_ips:
                    try:
                        if _ping_fn is not None:
                            response = _ping_fn(ip, count=1, timeout=1)
                            if response.success() and response.rtt_avg_ms >= 2.0:
                                pings.append(int(response.rtt_avg_ms))
                        else:
                            res = subprocess.run(
                                ["ping", "-n", "1", "-w", "1000", ip],
                                capture_output=True, text=True, creationflags=0x08000000
                            )
                            m = re.search(r'[=<](\d+)\s*(?:ms|мс)', res.stdout, re.IGNORECASE)
                            if m and int(m.group(1)) >= 2:
                                pings.append(int(m.group(1)))
                    except Exception:
                        pass

                if not pings:
                    targets = ["149.154.167.220", "api.telegram.org"]
                    try:
                        from bin.proxy.config import CFPROXY_DEFAULT_DOMAINS
                        if CFPROXY_DEFAULT_DOMAINS:
                            targets.insert(0, f"kws2.{CFPROXY_DEFAULT_DOMAINS[0]}")
                    except Exception:
                        pass
                    for host in targets:
                        try:
                            t0 = time.perf_counter()
                            with socket.create_connection((host, 443), timeout=1.5) as sock:
                                t_tcp = (time.perf_counter() - t0) * 1000
                                if t_tcp >= 5.0:
                                    pings.append(int(t_tcp))
                                else:
                                    with ssl_ctx.wrap_socket(sock, server_hostname=host):
                                        t_tls = (time.perf_counter() - t0) * 1000
                                    if t_tls >= 5.0:
                                        pings.append(int(t_tls / 2))
                        except Exception:
                            pass

                if pings:
                    ms = sum(pings) // len(pings)
                    color = "#2eb82e" if ms < 200 else ("#f1c40f" if ms < 350 else "#ff4b4b")
                    self.after(0, lambda m=ms, c=color: self.tg_ping_label.configure(text=f"{m} ms", text_color=c))
                else:
                    self.after(0, lambda: self.tg_ping_label.configure(text="Error", text_color="#ff4b4b"))
            else:
                if not _idle_shown:
                    _idle_shown = True
                    self.after(0, lambda: self.tg_ping_label.configure(text="-- ms", text_color="#555555"))
            for _ in range(6):
                if not self._alive:
                    break
                time.sleep(0.5)

    def update_border_color(self):
        pass

    def on_method_change(self, choice):
        self.save_config()
        for k, row in getattr(self, "_cm_rows", {}).items():
            row.set_active(k == choice)
        self.log(f"Выбран обход DPI: {choice}")
        if self.winws_running:
            self.toggle_winws(force_start=True)

    def monitor_loop(self):
        scan_counter = 0
        first_scan = True
        running_procs = set()
        while self._alive:
            try:
                current_mtime = self._get_methods_mtime_key()
                if current_mtime != self.last_methods_mtime:
                    self.after(0, self.refresh_methods_ui)

                dpi_proc = getattr(self, "dpi_process", None)
                watch_tg = self.auto_tg_process_var.get()
                force_scan = getattr(self, "force_proc_scan", False)
                if force_scan:
                    self.force_proc_scan = False

                need_proc_scan = False
                if watch_tg and (scan_counter % 3 == 0 or force_scan or first_scan):
                    need_proc_scan = True
                elif dpi_proc is None and (first_scan or force_scan or (self.winws_running and scan_counter % 3 == 0)):
                    need_proc_scan = True

                if need_proc_scan:
                    running_procs = {p.info['name'].lower() for p in psutil.process_iter(['name']) if p.info['name']}
                    scan_counter = 0
                    first_scan = False
                scan_counter += 1

                if dpi_proc is not None:
                    dpi_alive = (dpi_proc.poll() is None)
                    if not dpi_alive:
                        self.dpi_process = None
                    now_winws = dpi_alive and not self.is_testing and not getattr(self, "cancel_testing", False)
                else:
                    now_winws = ('winws.exe' in running_procs) and not self.is_testing and not getattr(self, "cancel_testing", False)

                if self.winws_running and not now_winws and not self.is_testing and not getattr(self, "_stopping_winws", False):
                    self.winws_running = False
                    self.manage_hosts(False)
                    self.after(0, lambda: self.log("Процесс winws.exe неожиданно завершился", tag="error"))
                elif not getattr(self, "_stopping_winws", False):
                    self.winws_running = now_winws

                if watch_tg:
                    tg_is_running = 'telegram.exe' in running_procs
                    if tg_is_running and not self.tg_proc_was_running:
                        self.tg_proc_was_running = True
                        if not self.tg_running and not self.port_occupied:
                            self.after(0, self.toggle_tg)
                    elif not tg_is_running and self.tg_proc_was_running:
                        self.tg_proc_was_running = False
                        if self.tg_running:
                            self.after(0, self.toggle_tg)
                else:
                    self.tg_proc_was_running = False

                if not self.tg_running:
                    if need_proc_scan or (scan_counter % 3 == 0):
                        self.port_occupied = self.is_port_busy(self.get_tg_port())
                else:
                    self.port_occupied = False
                self.after(0, self.update_ui)
            except Exception:
                pass
            time.sleep(1)

    def refresh_methods_ui(self):
        old_choice = self.method_var.get()
        old_auto_choice = self.auto_dpi_method_var.get()
        self.load_methods()
        new_values = list(self.methods.keys()) if self.methods else ["Нет методов"]
        dd_values = self._get_method_dropdown_values()
        self.method_menu.configure(values=dd_values)
        if hasattr(self, 'auto_method_menu') and self.auto_method_menu:
            self.auto_method_menu.configure(values=dd_values)
        if old_choice in new_values:
            self.method_var.set(old_choice)
        elif new_values:
            self.method_var.set(new_values[0])
        if old_auto_choice in new_values:
            self.auto_dpi_method_var.set(old_auto_choice)
        elif new_values:
            self.auto_dpi_method_var.set(new_values[0])
        if hasattr(self, "cm_list_lay"):
            self._refresh_custom_methods_list()
        self.log("Список методов обновлен")

    def open_secret_image(self):
        self.easter_clicks += 1
        if self.easter_clicks >= 10:
            self.easter_clicks = 0
            img_path = os.path.join(wgo_path, "Secret.png")
            if os.path.exists(img_path):
                os.startfile(img_path)

    def animate_logo_glint(self):
        if hasattr(self, "logo_widget") and self.logo_widget:
            self.logo_widget.trigger_sweep()

    def show_whats_new(self):
        if self.whats_new_win is not None:
            try:
                self.whats_new_win.raise_()
                self.whats_new_win.activateWindow()
                return
            except RuntimeError:
                self.whats_new_win = None
        dlg = QDialog(self)
        self.whats_new_win = dlg
        dlg.setWindowTitle("Что нового?")
        dlg.setFixedSize(460, 680)
        dlg.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowTitleHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        if os.path.exists(icon_path):
            dlg.setWindowIcon(QIcon(icon_path))
        dlg.setStyleSheet(f"QDialog {{ background-color: {'#0a0a0a' if self.is_dark() else '#f4f4f4'}; }}")
        apply_dwm_titlebar_theme(dlg, self.is_dark())

        accent = getattr(self, "temp_accent_color", "#408080")

        def hex_to_rgba(hex_str, alpha):
            h_str = hex_str.lstrip('#')
            if len(h_str) != 6:
                return hex_str
            r, g, b = int(h_str[0:2], 16), int(h_str[2:4], 16), int(h_str[4:6], 16)
            r_d = int(r * alpha + 13 * (1 - alpha))
            g_d = int(g * alpha + 13 * (1 - alpha))
            b_d = int(b * alpha + 13 * (1 - alpha))
            r_l = int(r * alpha + 244 * (1 - alpha))
            g_l = int(g * alpha + 244 * (1 - alpha))
            b_l = int(b * alpha + 244 * (1 - alpha))
            return (f"#{r_l:02x}{g_l:02x}{b_l:02x}", f"#{r_d:02x}{g_d:02x}{b_d:02x}")

        root = RoundedFrame(self, dlg, fg_color=("#f4f4f4", "#0a0a0a"), corner_radius=0)
        dlg_lay = QVBoxLayout(dlg)
        dlg_lay.setContentsMargins(0, 0, 0, 0)
        dlg_lay.addWidget(root)

        r_lay = QVBoxLayout(root)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(0)

        hdr = QWidget(root)
        hdr_lay = QVBoxLayout(hdr)
        hdr_lay.setContentsMargins(24, 20, 24, 8)
        hdr_lay.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.addWidget(ThemedLabel(self, "ЧТО НОВОГО", hdr, font_spec=("Orbitron", 13, "bold"), text_color=accent))
        top_row.addStretch()
        top_row.addWidget(ThemedLabel(
            self, f"v{CURRENT_VERSION}", hdr, font_spec=("Segoe UI", 12, "bold"),
            fg_color=hex_to_rgba(accent, 0.18), text_color=accent, corner_radius=6, pad_x=10, pad_y=2,
            align=Qt.AlignmentFlag.AlignCenter
        ))
        hdr_lay.addLayout(top_row)
        hdr_lay.addWidget(ThemedLabel(self, "Обновление WGo", hdr, font_spec=("Segoe UI", 26, "bold"), text_color=("#111111", "#ffffff")))
        hdr_lay.addSpacing(6)
        div = RoundedFrame(self, hdr, fg_color=accent)
        div.setFixedHeight(2)
        hdr_lay.addWidget(div)
        r_lay.addWidget(hdr)

        scroll = SmoothScrollArea(self, root, thumb_color=("#c4c4ca", "#222226"), hover_color=accent)
        sc_w = QWidget(scroll)
        sc_w.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(sc_w)
        sc_lay.setContentsMargins(24, 6, 24, 10)
        sc_lay.setSpacing(8)
        scroll.setWidget(sc_w)
        r_lay.addWidget(scroll, 1)

        dev_card = RoundedFrame(self, sc_w, fg_color=hex_to_rgba(accent, 0.10), border_color=accent, border_width=1, corner_radius=14)
        dc_lay = QVBoxLayout(dev_card)
        dc_lay.setContentsMargins(14, 12, 14, 14)
        dc_lay.setSpacing(4)
        dh = QHBoxLayout()
        dh.addWidget(ThemedLabel(self, "ОТ РАЗРАБОТЧИКА", dev_card, font_spec=("Segoe UI", 12, "bold"), text_color=accent))
        dh.addStretch()
        dh.addWidget(ThemedLabel(self, "Windows220_22", dev_card, font_spec=("Segoe UI", 11, "bold"), text_color=("#666666", "#888888")))
        dc_lay.addLayout(dh)
        dev_text = "WGo 1.7.0 - самое крупное обновление программы. Полностью новый широкий интерфейс, конструктор своих методов с обменом кодами, встроенная диагностика и студия тем с обоями. Добавлено автообновление базы методов и списков без переустановки программы. С наступающим Новым годом!"
        dc_lay.addWidget(ThemedLabel(self, dev_text, dev_card, font_spec=("Segoe UI", 13), text_color=("#1a1a1a", "#e6e6e6"), wrap=True))
        sc_lay.addWidget(dev_card)

        sections = [
            {
                "title": "ДОБАВЛЕНО",
                "color": "#2eb82e",
                "items": [
                    "Новый широкий интерфейс с боковым меню и плавными переходами",
                    "Карточки сервисов на главной с пингом, перетаскиванием и своими сайтами",
                    "Конструктор «Свой метод» с авто-генерацией и обменом кодами (WGO-...)",
                    "Диагностика: проверка ПК, «Кто блокирует?» и поиск доменов приложений",
                    "Студия тем: свои цвета, обои на фон и обмен кодами с картинкой (WGT2-...)",
                    "Обновление базы методов и списков из облака без обновления самой программы",
                    "Новогоднее оформление (можно отключить в настройках)"
                ]
            },
            {
                "title": "ИЗМЕНЕНО",
                "color": "#0ea5e9",
                "items": [
                    "Новый фирменный логотип WGo с анимацией",
                    "Системные и пользовательские методы разделены в списке",
                    "Обновленный раздел «Сайты» для управления списками и исключениями",
                    "Улучшено сохранение ваших настроек, списков и своих методов при обновлении"
                ]
            },
            {
                "title": "ИСПРАВЛЕНО",
                "color": "#ffbc04",
                "items": [
                    "Стабильность работы и остановки служб обхода",
                    "Отображение кнопок и элементов на разных темах оформления",
                    "Мелкие ошибки интерфейса и логирования"
                ]
            }
        ]

        for sec in sections:
            items = sec.get("items", [])
            if not items:
                continue
            st_row = QHBoxLayout()
            st_row.setContentsMargins(0, 6, 0, 2)
            st_row.setSpacing(6)
            bar = RoundedFrame(self, sc_w, fg_color=sec["color"], corner_radius=2)
            bar.setFixedSize(4, 14)
            st_row.addWidget(bar)
            st_row.addWidget(ThemedLabel(self, sec["title"], sc_w, font_spec=("Segoe UI", 12, "bold"), text_color=("#555555", "#999999")))
            st_row.addStretch()
            sc_lay.addLayout(st_row)

            card = RoundedFrame(self, sc_w, fg_color=("#ececec", "#121212"), border_color=("#d8d8d8", "#1f1f1f"), border_width=1, corner_radius=12)
            card_lay = QVBoxLayout(card)
            card_lay.setContentsMargins(12, 4, 12, 4)
            card_lay.setSpacing(0)
            for idx, text in enumerate(items):
                ir = QHBoxLayout()
                ir.setContentsMargins(0, 7, 0, 7)
                ir.setSpacing(10)
                dot = RoundedFrame(self, card, fg_color=sec["color"], corner_radius=3)
                dot.setFixedSize(6, 6)
                ir.addWidget(dot)
                ir.addWidget(ThemedLabel(self, text, card, font_spec=("Segoe UI", 13), text_color=("#1a1a1a", "#e6e6e6"), wrap=True), 1)
                card_lay.addLayout(ir)
                if idx < len(items) - 1:
                    sep = RoundedFrame(self, card, fg_color=("#dedede", "#1c1c1c"))
                    sep.setFixedHeight(1)
                    card_lay.addWidget(sep)
            sc_lay.addWidget(card)

        sc_lay.addStretch()

        closed_flag = {"done": False}

        def close_forever():
            if closed_flag["done"]:
                return
            closed_flag["done"] = True
            self.config["last_seen_version"] = CURRENT_VERSION
            self.save_config()
            win = self.whats_new_win
            self.whats_new_win = None
            if win is not None:
                try:
                    win.accept()
                except Exception:
                    pass

        dlg.rejected.connect(close_forever)

        btn_wrap = QHBoxLayout()
        btn_wrap.setContentsMargins(24, 6, 24, 18)
        btn_ok = StyledButton(
            self, text="ПОНЯТНО", command=close_forever, parent=root,
            fg_color="transparent", border_width=2, border_color=accent,
            text_color=accent, hover_color=hex_to_rgba(accent, 0.2),
            height=44, font_spec=("Segoe UI", 14, "bold"), corner_radius=12
        )
        btn_wrap.addWidget(btn_ok)
        r_lay.addLayout(btn_wrap)

        screen = QApplication.primaryScreen().geometry()
        dlg.move(screen.center().x() - 230, screen.center().y() - 340)
        dlg.show()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    try:
        window = WGoApp()
        sys.exit(app.exec())
    except Exception:
        QMessageBox.critical(None, "Crash Error", traceback.format_exc())
