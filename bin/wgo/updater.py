import os
import re
import sys
import time
import threading
import subprocess
from PyQt6.QtWidgets import QApplication

def parse_version(v_str):
    try:
        cleaned = re.sub(r'[^0-9.]', '', str(v_str)).strip('.')
        return [int(x) for x in cleaned.split('.') if x.isdigit()]
    except Exception:
        return [0]

def _ps_quote(path_str):
    return str(path_str).replace("'", "''")

def _build_clean_env():
    env = os.environ.copy()
    drop_prefixes = ("_PYI", "_MEIPASS", "NUITKA", "PYTHON")
    drop_exact = {"QT_SCALE_FACTOR", "QT_ENABLE_HIGHDPI_SCALING", "TCL_LIBRARY", "TK_LIBRARY"}
    for k in list(env.keys()):
        ku = k.upper()
        if ku in drop_exact or any(ku.startswith(pref) for pref in drop_prefixes):
            env.pop(k, None)
    return env

class UpdaterMixin:
    def get_version_url(self):
        return f"{self._update_url}?t={int(time.time())}"

    def fetch_update_info(self):
        import requests
        try:
            r = requests.get(self.get_version_url(), headers={"Cache-Control": "no-cache", "Pragma": "no-cache"}, timeout=5)
            if r.status_code == 200 and r.text.strip():
                text = r.text
                lines = text.strip().splitlines()
                match_v = re.search(r'CURRENT_VERSION\s*=\s*["\']([^"\']+)["\']', text)
                if match_v:
                    online_v_str = match_v.group(1).strip()
                    match_url = re.search(r'(https?://[^\s"\']+)', text)
                    online_url = match_url.group(1).strip() if match_url else ""
                else:
                    online_v_str = lines[0].strip() if lines else ""
                    online_url = lines[1].strip() if len(lines) > 1 else ""
                if online_v_str:
                    return online_v_str, online_url or self._download_url
        except Exception:
            pass
        return None, None

    def force_update_check(self):
        self._toast_dismissed_ver = None
        self.after(0, lambda: self._notify_update_status("checking", "Проверка обновлений..."))

        def check_thread():
            online_v_str, online_url = self.fetch_update_info()
            if not online_v_str:
                self.after(0, lambda: self.log("Сбой подключения к серверам обновлений", tag="error"))
                self.after(0, lambda: self._notify_update_status("error_check", "Сбой проверки"))
                return

            if parse_version(online_v_str) > parse_version(self.current_version):
                self.new_version_url = online_url
                self.has_update = True
                self._latest_online_version = online_v_str
                if getattr(self, "update_is_ready", False):
                    self.after(0, lambda v=online_v_str: self._notify_update_status("ready", "Готово к установке", v))
                else:
                    self.after(0, lambda v=online_v_str: self.apply_update_ui(v))
                    if not getattr(self, "is_downloading_update", False):
                        self.after(0, lambda v=online_v_str: self.log(f"Найдена новая версия: {v}"))
                        threading.Thread(target=self.download_update_in_background, args=(online_url, online_v_str), daemon=True).start()
            else:
                self.has_update = False
                self.after(0, self.apply_success_ui)
                self.after(0, lambda: self.log("Проверка завершена: установлена свежая версия"))

        threading.Thread(target=check_thread, daemon=True).start()

    def auto_update_checker(self):
        while self._alive:
            if self.disable_updates_var.get():
                time.sleep(1)
                continue
            try:
                online_v_str, online_url = self.fetch_update_info()
                if online_v_str:
                    if parse_version(online_v_str) > parse_version(self.current_version):
                        if online_url:
                            self.new_version_url = online_url
                        self._latest_online_version = online_v_str
                        if getattr(self, "update_is_ready", False):
                            self.after(0, lambda v=online_v_str: self._notify_update_status("ready", "Готово к установке", v))
                        elif not getattr(self, "is_downloading_update", False):
                            self.has_update = True
                            self.after(0, lambda v=online_v_str: self.apply_update_ui(v))
                            self.after(0, lambda v=online_v_str: self.log(f"Найдена новая версия: {v}"))
                            threading.Thread(target=self.download_update_in_background, args=(online_url, online_v_str), daemon=True).start()
                    else:
                        self.has_update = False
                        self.after(0, self.apply_success_ui)
            except Exception:
                pass

            try:
                interval = int(self.config.get("update_check_interval", 60))
                interval = max(30, min(3600, interval))
            except Exception:
                interval = 60

            for _ in range(interval):
                if not self._alive or self.disable_updates_var.get():
                    break
                time.sleep(1)

    def apply_success_ui(self):
        self._notify_update_status("up_to_date", "Свежая версия")
        self.update_border_color()

    def apply_update_ui(self, version=None):
        v = version or getattr(self, "_latest_online_version", "")
        self._notify_update_status("downloading", "Скачивание в фоне...", v)
        self.update_border_color()

    def _verify_zip(self, zip_path):
        import zipfile
        if not os.path.exists(zip_path) or not zipfile.is_zipfile(zip_path):
            return False
        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                return zf.testzip() is None and len(zf.namelist()) > 0
        except Exception:
            return False

    def download_update_in_background(self, url, target_version="latest"):
        import requests
        import concurrent.futures

        if getattr(self, "is_downloading_update", False):
            return
        self.is_downloading_update = True
        self.update_is_ready = False
        try:
            url = url.strip()
            cache_dir = os.path.join(os.environ.get("TEMP", self._wgo_dir), "WGo_update_cache")
            os.makedirs(cache_dir, exist_ok=True)

            safe_ver = re.sub(r'[^0-9a-zA-Z._-]', '', str(target_version))
            expected_name = f"WGo_v{safe_ver}.zip"
            final_zip_path = os.path.join(cache_dir, expected_name)
            part_zip_path = final_zip_path + ".part"

            if self._verify_zip(final_zip_path):
                self.update_file_path = final_zip_path
                self.update_is_ready = True
                self.after(0, lambda v=safe_ver: self.log(f"Архив обновления v{v} найден в кэше!"))
                self.after(0, lambda v=safe_ver: self._notify_update_status("ready", "Готово к установке", v))
                return

            for file in os.listdir(cache_dir):
                if file != expected_name:
                    try:
                        os.remove(os.path.join(cache_dir, file))
                    except Exception:
                        pass

            self.after(0, lambda: self.log("Скачивание обновления..."))
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0'}

            last_err = None
            for attempt in range(3):
                if not self._alive:
                    return
                if os.path.exists(part_zip_path):
                    try:
                        os.remove(part_zip_path)
                    except Exception:
                        pass
                try:
                    session = requests.Session()
                    final_url = url
                    total_len = 0
                    accept_ranges = False
                    if attempt == 0:
                        try:
                            head_resp = session.head(url, headers=headers, allow_redirects=True, timeout=12)
                            if head_resp.status_code == 200:
                                final_url = head_resp.url
                                total_len = int(head_resp.headers.get('Content-Length', 0) or 0)
                                accept_ranges = head_resp.headers.get('Accept-Ranges', '').lower() == 'bytes'
                        except Exception:
                            total_len = 0
                            accept_ranges = False

                    if attempt == 0 and total_len > 2097152 and accept_ranges:
                        num_threads = 6
                        chunk_size = total_len // num_threads
                        ranges = [(i * chunk_size, (i + 1) * chunk_size - 1 if i < num_threads - 1 else total_len - 1) for i in range(num_threads)]

                        with open(part_zip_path, 'wb') as f:
                            f.truncate(total_len)

                        downloaded = 0
                        lock = threading.Lock()
                        last_ui_update = [0.0]

                        def download_chunk(byte_range):
                            nonlocal downloaded
                            start, end = byte_range
                            r_headers = headers.copy()
                            r_headers['Range'] = f'bytes={start}-{end}'
                            with session.get(final_url, headers=r_headers, stream=True, timeout=30) as r:
                                r.raise_for_status()
                                with open(part_zip_path, 'r+b') as f:
                                    f.seek(start)
                                    for data in r.iter_content(chunk_size=262144):
                                        if not self._alive:
                                            return
                                        if data:
                                            f.write(data)
                                            with lock:
                                                downloaded += len(data)
                                                now = time.time()
                                                if now - last_ui_update[0] > 0.15 or downloaded >= total_len:
                                                    last_ui_update[0] = now
                                                    pct = min(100, int((downloaded / total_len) * 100))
                                                    mb_done = downloaded / 1048576
                                                    mb_tot = total_len / 1048576
                                                    self.after(0, lambda p=pct, v=safe_ver: self._notify_update_status("downloading", f"Загрузка: {p}%", v))

                        with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
                            futures = [executor.submit(download_chunk, r) for r in ranges]
                            for fut in concurrent.futures.as_completed(futures):
                                fut.result()
                    else:
                        with session.get(final_url, headers=headers, stream=True, allow_redirects=True, timeout=30) as response:
                            response.raise_for_status()
                            total_len = int(response.headers.get('Content-Length', 0) or 0)
                            downloaded = 0
                            last_ui_t = 0.0
                            with open(part_zip_path, 'wb') as f:
                                for chunk in response.iter_content(chunk_size=524288):
                                    if not self._alive:
                                        return
                                    if chunk:
                                        f.write(chunk)
                                        downloaded += len(chunk)
                                        now = time.time()
                                        if now - last_ui_t > 0.15 or (total_len > 0 and downloaded >= total_len):
                                            last_ui_t = now
                                            mb_done = downloaded / 1048576
                                            if total_len > 0:
                                                pct = min(100, int((downloaded / total_len) * 100))
                                                mb_tot = total_len / 1048576
                                                self.after(0, lambda p=pct, v=safe_ver: self._notify_update_status("downloading", f"Загрузка: {p}%", v))
                                            else:
                                                self.after(0, lambda d=mb_done, v=safe_ver: self._notify_update_status("downloading", f"Загрузка: {d:.1f} МБ", v))

                    if self._verify_zip(part_zip_path):
                        os.replace(part_zip_path, final_zip_path)
                        self.update_file_path = final_zip_path
                        self.update_is_ready = True
                        self.after(0, lambda: self.log("Обновление успешно загружено и проверено!"))
                        self.after(0, lambda v=safe_ver: self._notify_update_status("ready", "Готово к установке", v))
                        return
                    last_err = ValueError("Архив поврежден")
                except Exception as exc:
                    last_err = exc
                if attempt < 2:
                    time.sleep(attempt + 1)

            if os.path.exists(part_zip_path):
                try:
                    os.remove(part_zip_path)
                except Exception:
                    pass
            self.after(0, lambda err=last_err: self.log(f"Ошибка загрузки обновления: {err}", tag="error"))
            self.after(0, lambda v=safe_ver: self._notify_update_status("error_dl", "Скачать вручную", v))
        except Exception as e:
            self.after(0, lambda err=e: self.log(f"Ошибка загрузки обновления: {err}", tag="error"))
            self.after(0, lambda: self._notify_update_status("error_dl", "Скачать вручную"))
        finally:
            self.is_downloading_update = False

    def _build_update_ps1(self, update_zip, target_dir, target_exe, running_exe, app_pid, self_delete=False):
        q_zip = _ps_quote(update_zip)
        q_target = _ps_quote(target_dir)
        q_exe = _ps_quote(target_exe)
        q_run = _ps_quote(running_exe)
        exe_stem = _ps_quote(os.path.splitext(os.path.basename(target_exe))[0])
        run_stem = _ps_quote(os.path.splitext(os.path.basename(running_exe))[0])
        cleanup_line = 'Remove-Item -Path $MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue' if self_delete else ''

        return f"""$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "       ОТЛАДОЧНАЯ КОНСОЛЬ WGo UPDATER     " -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Архив: {q_zip}" -ForegroundColor DarkGray
Write-Host "Папка назначения: {q_target}" -ForegroundColor DarkGray
Write-Host "Целевой файл: {q_exe}" -ForegroundColor DarkGray
Write-Host ""

function Stop-WinDivertDriver {{
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {{
        Get-Process -Name "winws" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        $svcNames = @("WinDivert", "WinDivert14", "monkey")
        Get-Service -ErrorAction SilentlyContinue | Where-Object {{ $_.Name -match 'windivert|monkey|winws' }} | ForEach-Object {{
            if ($svcNames -notcontains $_.Name) {{ $svcNames += $_.Name }}
        }}
        foreach ($svc in $svcNames) {{
            & sc.exe stop $svc *> $null
            & sc.exe delete $svc *> $null
        }}
    }} finally {{
        $ErrorActionPreference = $prevPref
    }}
}}

function Stop-WGoProcesses([int]$MainPid, [string]$StemA, [string]$StemB) {{
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {{
        for ($w = 0; $w -lt 16; $w++) {{
            $p = Get-Process -Id $MainPid -ErrorAction SilentlyContinue
            if (-not $p) {{ break }}
            Start-Sleep -Milliseconds 250
        }}
        $names = @($StemA, $StemB, "WGo") | Where-Object {{ $_ -and $_.ToLower() -notin @("python", "pythonw", "py") }} | Select-Object -Unique
        foreach ($nm in $names) {{
            Get-Process -Name $nm -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        }}
        if (Get-Process -Id $MainPid -ErrorAction SilentlyContinue) {{
            Stop-Process -Id $MainPid -Force -ErrorAction SilentlyContinue
        }}
    }} finally {{
        $ErrorActionPreference = $prevPref
    }}
}}

function Merge-ListFile($Entry, [string]$DestPath) {{
    $sr = New-Object System.IO.StreamReader($Entry.Open(), [System.Text.Encoding]::UTF8, $true)
    $newText = $sr.ReadToEnd()
    $sr.Dispose()

    $existingLines = [System.IO.File]::ReadAllLines($DestPath, [System.Text.Encoding]::UTF8)
    $seen = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
    $out = New-Object 'System.Collections.Generic.List[string]'
    foreach ($ln in $existingLines) {{
        $out.Add($ln)
        $tr = $ln.Trim()
        if ($tr -and -not $tr.StartsWith('#')) {{ [void]$seen.Add($tr) }}
    }}
    $added = 0
    foreach ($ln in ($newText -split "`r?`n")) {{
        $tr = $ln.Trim()
        if ($tr -and -not $tr.StartsWith('#') -and -not $seen.Contains($tr)) {{
            $out.Add($tr)
            [void]$seen.Add($tr)
            $added++
        }}
    }}
    if ($added -gt 0) {{
        [System.IO.File]::WriteAllLines($DestPath, $out, (New-Object System.Text.UTF8Encoding($false)))
    }}
    return $added
}}

try {{
    $targetExe = '{q_exe}'
    $runningExe = '{q_run}'
    $zip = '{q_zip}'
    $target = '{q_target}'

    Write-Host "[1/4] Ожидание завершения WGo (PID: {app_pid}) и остановка WinDivert..." -ForegroundColor Yellow
    Stop-WGoProcesses -MainPid {app_pid} -StemA '{exe_stem}' -StemB '{run_stem}'
    Stop-WinDivertDriver
    Start-Sleep -Milliseconds 600

    $oldExe = "$targetExe.old"
    if (Test-Path -LiteralPath $oldExe) {{ Remove-Item -LiteralPath $oldExe -Force -ErrorAction SilentlyContinue }}

    Write-Host " -> Освобождение $targetExe..." -ForegroundColor Gray
    $ready = $false
    for ($i = 1; $i -le 30; $i++) {{
        if (-not (Test-Path -LiteralPath $targetExe)) {{
            $ready = $true
            break
        }}
        try {{
            Move-Item -LiteralPath $targetExe -Destination $oldExe -Force -ErrorAction Stop
            $ready = $true
            Write-Host " -> Старый файл переименован в WGo.exe.old" -ForegroundColor Green
            break
        }} catch {{
            Stop-WGoProcesses -MainPid {app_pid} -StemA '{exe_stem}' -StemB '{run_stem}'
            Stop-WinDivertDriver
            Write-Host " -> Попытка $i/30: файл еще занят..." -ForegroundColor DarkYellow
            Start-Sleep -Milliseconds 500
        }}
    }}
    if (-not $ready) {{
        throw "Не удалось освободить $targetExe за 15 секунд!"
    }}

    Write-Host "`n[2/4] Распаковка файлов обновления..." -ForegroundColor Yellow
    if (-not (Test-Path -LiteralPath $zip)) {{
        throw "Файл архива не найден по пути: $zip"
    }}

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [System.IO.Compression.ZipFile]::OpenRead($zip)
    Write-Host " -> Всего записей в архиве: $($archive.Entries.Count)" -ForegroundColor Gray

    $preserveLists = @('lists/list-exclude.txt', 'lists/ipset-exclude.txt', 'lists/methods-custom.txt')
    $extractedCount = 0
    $mergedCount = 0

    try {{
        foreach ($entry in $archive.Entries) {{
            $norm = $entry.FullName -replace '\\\\', '/'
            $parts = @($norm.Split('/') | Where-Object {{ $_ -ne '' }})
            if ($parts.Count -eq 0 -or $norm.EndsWith('/')) {{ continue }}

            if ($parts.Count -gt 1 -and $parts[0].ToLower() -like 'wgo*') {{
                $rel = [string]::Join('/', $parts[1..($parts.Count-1)])
            }} else {{
                $rel = [string]::Join('/', $parts)
            }}
            $relLower = $rel.ToLower()

            if (-not $rel -or $relLower.EndsWith('config.json') -or $relLower.EndsWith('stats.json')) {{
                Write-Host " [ПРОПУСК] $rel" -ForegroundColor DarkGray
                continue
            }}

            $dest = Join-Path $target $rel
            if ($preserveLists -contains $relLower -and (Test-Path -LiteralPath $dest)) {{
                Write-Host " [СОХРАНЕН] $rel" -ForegroundColor DarkGray
                continue
            }}

            if ($relLower.StartsWith('lists/') -and $relLower.EndsWith('.txt') -and $relLower -ne 'lists/methods.txt' -and (Test-Path -LiteralPath $dest)) {{
                $added = Merge-ListFile -Entry $entry -DestPath $dest
                Write-Host " [ОБНОВЛЕН] $rel (+$added)" -ForegroundColor Cyan
                $mergedCount++
                continue
            }}

            $parent = Split-Path -Parent $dest
            if ($parent -and -not (Test-Path -LiteralPath $parent)) {{
                New-Item -ItemType Directory -Path $parent -Force | Out-Null
            }}
            Write-Host " [ЗАМЕНА] $rel" -ForegroundColor White
            $written = $false
            for ($try = 1; $try -le 6; $try++) {{
                try {{
                    [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
                    $written = $true
                    break
                }} catch {{
                    Stop-WinDivertDriver
                    Start-Sleep -Milliseconds 400
                    if ($try -eq 6) {{ throw }}
                }}
            }}
            if ($written) {{ $extractedCount++ }}
        }}
    }} finally {{
        $archive.Dispose()
    }}
    Write-Host " -> Распаковано: $extractedCount, обновлено списков: $mergedCount" -ForegroundColor Green

    Write-Host "`n[3/4] Очистка временных файлов..." -ForegroundColor Yellow
    Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $oldExe) {{ Remove-Item -LiteralPath $oldExe -Force -ErrorAction SilentlyContinue }}
    if ($runningExe -and $runningExe -ne $targetExe -and $runningExe.ToLower().EndsWith('.exe') -and (Test-Path -LiteralPath $runningExe)) {{
        Remove-Item -LiteralPath $runningExe -Force -ErrorAction SilentlyContinue
    }}
    Write-Host " -> Готово." -ForegroundColor Green

    Write-Host "`n[4/4] Запуск обновленного WGo..." -ForegroundColor Yellow
    if (-not (Test-Path -LiteralPath $targetExe)) {{
        throw "Исполняемый файл не найден после распаковки: $targetExe"
    }}
    Unblock-File -LiteralPath $targetExe -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath $target -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

    foreach ($pat in @('Env:_PYI*', 'Env:_MEIPASS*', 'Env:NUITKA*', 'Env:PYTHON*', 'Env:QT_*', 'Env:TCL_LIBRARY', 'Env:TK_LIBRARY')) {{
        Get-ChildItem $pat -ErrorAction SilentlyContinue | Remove-Item -ErrorAction SilentlyContinue
    }}

    Write-Host " -> Старт: $targetExe" -ForegroundColor Cyan
    Start-Process -FilePath $targetExe -WorkingDirectory $target
    Start-Sleep -Seconds 2
    if (-not (Get-Process -Name '{exe_stem}' -ErrorAction SilentlyContinue)) {{
        Start-Process -FilePath $targetExe -WorkingDirectory $target -Verb RunAs -ErrorAction SilentlyContinue
    }}

    Write-Host "`n==========================================" -ForegroundColor Green
    Write-Host "      ОБНОВЛЕНИЕ ЗАВЕРШЕНО УСПЕШНО!       " -ForegroundColor Green
    Write-Host "==========================================" -ForegroundColor Green
}} catch {{
    Write-Host "`n==========================================" -ForegroundColor Red
    Write-Host "        КРИТИЧЕСКАЯ ОШИБКА ОБНОВЛЕНИЯ      " -ForegroundColor Red
    Write-Host "==========================================" -ForegroundColor Red
    Write-Host "Сообщение: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Место: $($_.InvocationInfo.PositionMessage)" -ForegroundColor Yellow
    Write-Host "Стек вызовов:`n$($_.ScriptStackTrace)" -ForegroundColor DarkRed
    exit 1
}} finally {{
    {cleanup_line}
}}
"""

    def open_update_link(self):
        import webbrowser

        update_zip = getattr(self, 'update_file_path', None)
        if getattr(self, "update_is_ready", False) and update_zip and self._verify_zip(update_zip):
            self.log("Запуск установки обновления...")
            self._notify_update_status("installing", "Установка...")
            QApplication.processEvents()

            was_winws = getattr(self, "winws_running", False)
            self.stop_winws_service()
            if was_winws:
                self.manage_hosts(False)
            if self.tg_running:
                self.toggle_tg()
                tg_t = getattr(self, "tg_thread", None)
                if tg_t is not None and tg_t.is_alive():
                    tg_t.join(timeout=1.5)

            target_exe = os.path.join(self._base_path, "WGo.exe")
            running_exe = sys.executable if getattr(sys, 'frozen', False) else target_exe
            temp_dir = os.environ.get("TEMP", self._wgo_dir)
            ps1_path = os.path.join(temp_dir, "wgo_update.ps1")
            bat_path = os.path.join(temp_dir, "wgo_update.bat")

            is_dev = self.dev_mode_var.get()
            ps_script = self._build_update_ps1(
                update_zip, self._base_path, target_exe, running_exe, os.getpid(), self_delete=not is_dev
            )
            with open(ps1_path, "w", encoding="utf-8-sig") as f:
                f.write(ps_script)

            clean_env = _build_clean_env()
            if is_dev:
                bat_content = f"""@echo off
chcp 65001 > nul
title WGo Updater Debug Console
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{ps1_path}"
echo.
echo [DEV MODE] Консоль оставлена открытой.
"""
                with open(bat_path, "w", encoding="utf-8") as f:
                    f.write(bat_content)
                subprocess.Popen(
                    ["cmd.exe", "/k", bat_path],
                    cwd=temp_dir,
                    env=clean_env,
                    creationflags=0x00000010 | 0x00000200,
                    close_fds=True
                )
            else:
                subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ps1_path],
                    cwd=temp_dir,
                    env=clean_env,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=0x08000000 | 0x00000200,
                    close_fds=True
                )

            self._alive = False
            if self.tray_icon:
                ti = self.tray_icon
                self.tray_icon = None
                try:
                    ti.stop()
                except Exception:
                    pass
            try:
                self.hide()
                QApplication.quit()
            except Exception:
                pass
            threading.Timer(0.15, lambda: os._exit(0)).start()
        elif self.new_version_url:
            webbrowser.open(self.new_version_url)
        elif not getattr(self, "has_update", False) and not getattr(self, "is_downloading_update", False):
            self.force_update_check()
