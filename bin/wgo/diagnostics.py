import ctypes
from ctypes import wintypes
import concurrent.futures
import os
import re
import socket
import ssl
import struct
import subprocess
import threading
import time
import winreg
from urllib.parse import urlparse
import psutil

SYSTEM_NOISE_EXES = {
    "system", "system idle process", "registry", "smss.exe", "csrss.exe",
    "wininit.exe", "services.exe", "lsass.exe", "svchost.exe", "winlogon.exe",
    "dwm.exe", "fontdrvhost.exe", "spoolsv.exe", "searchindexer.exe",
    "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe",
    "runtimebroker.exe", "taskhostw.exe", "sihost.exe", "ctfmon.exe",
    "conhost.exe", "dllhost.exe", "audiodg.exe", "wmiprvse.exe", "msmpeng.exe",
    "nissrv.exe", "securityhealthservice.exe", "memory compression",
    "wgo.exe", "winws.exe", "winws2.exe", "python.exe", "pythonw.exe"
}

CONFLICT_DPI_EXES = {
    "goodbyedpi.exe": "GoodbyeDPI",
    "byedpi.exe": "ByeDPI",
    "ciadpi.exe": "ByeDPI (ciadpi)",
    "spoofdpi.exe": "SpoofDPI",
    "dpitunnel.exe": "DPI Tunnel",
}

CONFLICT_VPN_EXES = {
    "wireguard.exe": "WireGuard",
    "amneziavpn.exe": "AmneziaVPN",
    "amneziawg.exe": "AmneziaWG",
    "openvpn.exe": "OpenVPN",
    "warp-svc.exe": "Cloudflare WARP",
    "cloudflare warp.exe": "Cloudflare WARP",
    "xray.exe": "Xray / VLESS",
    "v2ray.exe": "V2Ray",
    "sing-box.exe": "sing-box",
    "mihomo.exe": "Mihomo / Clash",
    "clash-verge.exe": "Clash Verge",
    "hiddify.exe": "Hiddify",
    "nekoray.exe": "NekoRay",
    "nekobox.exe": "NekoBox",
    "outline.exe": "Outline VPN",
    "radminvpn.exe": "Radmin VPN",
    "zerotier-one_x64.exe": "ZeroTier",
    "protonvpn.exe": "Proton VPN",
    "nordvpn.exe": "NordVPN",
    "adguardvpn.exe": "AdGuard VPN",
}

ISP_BLOCK_MARKERS = (
    "warning.rt.ru", "zapret-info", "eais.rkn", "block.mts.ru", "blocked.mgts",
    "blackhole.beeline", "megafon.ru/block", "restricted.tele2", "fz-149",
    "федеральному закону № 149", "доступ к ресурсу ограничен",
    "доступ к информационному ресурсу ограничен", "единый реестр доменных имен",
    "ресурс заблокирован по решению"
)

FOREIGN_GEO_MARKERS = (
    "not available in your country", "not available in your region",
    "unavailable in your country", "unavailable in your region",
    "unsupported country", "access from your country", "geoblock", "geo-block",
    "region_not_supported", "restricted in your location", "blocked in your country",
    "недоступно в вашей стране", "недоступно в вашем регионе",
    "сервис недоступен в вашей стране", "sorry, you have been blocked",
    "error 1020", "sanctions", "ofac", "territory is not supported",
    "service is not available in your", "not supported in your country",
    "not available in russia", "russian federation"
)

WAF_MARKERS = (
    "just a moment...", "attention required! | cloudflare",
    "checking your browser", "ddos-guard", "cf-browser-verification"
)

def normalize_domain_input(raw):
    s = (raw or "").strip().lower()
    if not s:
        return ""
    s = re.sub(r"^https?://", "", s)
    s = s.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    s = s.split(":", 1)[0].strip(".")
    if "." not in s or not re.match(r"^[a-z0-9.-]+$", s):
        return ""
    return s

def is_bogon_or_stub_ip(ip):
    if not ip:
        return True
    if ip in ("0.0.0.0", "127.0.0.1", "255.255.255.255"):
        return True
    if ip.startswith(("127.", "10.", "192.168.", "169.254.", "0.")):
        return True
    if ip.startswith("172."):
        parts = ip.split(".")
        if len(parts) == 4 and parts[1].isdigit() and 16 <= int(parts[1]) <= 31:
            return True
    return False

def resolve_doh_ipv4(host, timeout=2.5):
    import requests
    endpoints = [
        (f"https://dns.google/resolve?name={host}&type=A", {"Accept": "application/json"}),
        (f"https://1.1.1.1/dns-query?name={host}&type=A", {"Accept": "application/dns-json"}),
    ]
    for url, hdrs in endpoints:
        try:
            r = requests.get(url, headers=hdrs, timeout=timeout)
            if r.status_code == 200:
                data = r.json()
                status = data.get("Status", 0)
                ips = []
                for ans in data.get("Answer", []) or []:
                    if ans.get("type") == 1 and ans.get("data"):
                        ips.append(ans["data"])
                return True, status, list(dict.fromkeys(ips))
        except Exception:
            continue
    return False, -1, []

def quick_tls_probe(host, path="/", timeout=2.6):
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        ips = list(dict.fromkeys(r[4][0] for r in infos))
    except Exception:
        return False, 0, "dns"
    if not ips or is_bogon_or_stub_ip(ips[0]):
        return False, 0, "dns_stub"

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = (
        f"GET {path} HTTP/1.1\r\nHost: {host}\r\n"
        f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0\r\n"
        f"Accept: */*\r\nConnection: close\r\n\r\n"
    ).encode("ascii", errors="ignore")

    last_err = "timeout"
    for ip in ips[:2]:
        sk = None
        try:
            sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sk.settimeout(timeout)
            t0 = time.perf_counter()
            sk.connect((ip, 443))
            t_tcp = (time.perf_counter() - t0) * 1000.0
            try:
                tls_sk = ctx.wrap_socket(sk, server_hostname=host)
            except ConnectionResetError:
                last_err = "tls_rst"
                continue
            except TimeoutError:
                last_err = "tls_timeout"
                continue
            except ssl.SSLEOFError:
                last_err = "tls_eof"
                continue
            except Exception:
                last_err = "tls_err"
                continue
            t_tls = (time.perf_counter() - t0) * 1000.0
            try:
                tls_sk.sendall(req)
                data = tls_sk.recv(512)
            except ConnectionResetError:
                last_err = "tls_rst"
                continue
            except TimeoutError:
                last_err = "tls_timeout"
                continue
            except ssl.SSLEOFError:
                last_err = "tls_eof"
                continue
            except Exception:
                last_err = "tls_err"
                continue
            finally:
                try:
                    tls_sk.close()
                except Exception:
                    pass
            if data:
                rtt = t_tcp if t_tcp >= 8.0 else max(1.0, t_tls / 2.0)
                first_line = data.split(b"\r\n", 1)[0].decode("latin1", errors="ignore")
                m = re.search(r"HTTP/\d(?:\.\d)?\s+(\d{3})", first_line)
                code = int(m.group(1)) if m else 200
                body_l = data.decode("utf-8", errors="ignore").lower()
                if any(mk in body_l for mk in ISP_BLOCK_MARKERS):
                    return False, int(round(rtt)), "isp_page"
                if code == 451 or (code == 403 and any(mk in body_l for mk in FOREIGN_GEO_MARKERS)):
                    return False, int(round(rtt)), "foreign_geo"
                return True, max(1, int(round(rtt))), f"http_{code}"
            last_err = "empty"
        except ConnectionResetError:
            last_err = "tcp_rst"
        except ConnectionRefusedError:
            last_err = "tcp_refused"
        except TimeoutError:
            last_err = "tcp_timeout"
        except Exception:
            last_err = "net_err"
        finally:
            if sk is not None:
                try:
                    sk.close()
                except Exception:
                    pass
    return False, 0, last_err

def analyze_domain(raw_input, lists_path=None):
    host = normalize_domain_input(raw_input)
    if not host:
        return {"error": "Некорректный домен"}

    in_general = False
    in_exclude = False
    if lists_path:
        for fn, flag in (("list-general.txt", "gen"), ("list-exclude.txt", "exc")):
            fp = os.path.join(lists_path, fn)
            if os.path.exists(fp):
                try:
                    with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                        entries = {ln.strip().lower() for ln in f if ln.strip() and not ln.strip().startswith("#")}
                    matched = host in entries or any(host.endswith("." + e) for e in entries)
                    if flag == "gen":
                        in_general = matched
                    else:
                        in_exclude = matched
                except Exception:
                    pass

    res = {
        "host": host,
        "in_general": in_general,
        "in_exclude": in_exclude,
        "dns": {"status": "fail", "detail": "", "ips": [], "doh_ips": [], "ms": 0},
        "tcp": {"status": "skip", "detail": "Не проверялся", "ms": 0, "ip": ""},
        "tls": {"status": "skip", "detail": "Не проверялся", "ms": 0},
        "http": {"status": "skip", "detail": "Не проверялся", "code": 0, "server": ""},
        "verdict_code": "unknown",
        "verdict_level": "warn",
        "verdict_title": "",
        "verdict_desc": "",
        "can_add_bypass": False,
    }

    t0 = time.perf_counter()
    local_ips = []
    local_dns_err = ""
    try:
        infos = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        local_ips = list(dict.fromkeys(r[4][0] for r in infos))
    except Exception as e:
        local_dns_err = str(e)
    dns_ms = max(1, int(round((time.perf_counter() - t0) * 1000.0)))

    doh_ok, doh_status, doh_ips = resolve_doh_ipv4(host, timeout=2.5)
    res["dns"]["ips"] = local_ips
    res["dns"]["doh_ips"] = doh_ips
    res["dns"]["ms"] = dns_ms

    if not local_ips:
        if doh_ok and doh_status == 3:
            res["dns"]["status"] = "fail"
            res["dns"]["detail"] = "Домен не существует (NXDOMAIN)"
            res["verdict_code"] = "nxdomain"
            res["verdict_level"] = "error"
            res["verdict_title"] = "Домен не существует"
            res["verdict_desc"] = "Проверьте правильность написания адреса. Ни системный DNS, ни Google/Cloudflare DNS не нашли такой домен."
            return res
        if doh_ok and doh_ips:
            res["dns"]["status"] = "fail"
            res["dns"]["detail"] = f"Локальный DNS не ответил (DoH: {doh_ips[0]})"
            res["verdict_code"] = "rf_dns"
            res["verdict_level"] = "error"
            res["verdict_title"] = "Заблокировано в РФ на уровне DNS"
            res["verdict_desc"] = f"DNS провайдера не отдает адрес домена, хотя публичный DoH вернул {doh_ips[0]}. Включите DoH (1.1.1.1 / 8.8.8.8) в браузере или Windows."
            res["can_add_bypass"] = not in_general
            return res
        res["dns"]["status"] = "fail"
        res["dns"]["detail"] = f"Ошибка DNS ({local_dns_err or 'нет ответа'})"
        res["verdict_code"] = "nxdomain"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Не удалось определить IP домена"
        res["verdict_desc"] = "DNS не вернул IP-адрес. Возможно ошибка в имени домена или нет доступа к DNS-серверу."
        return res

    if is_bogon_or_stub_ip(local_ips[0]):
        res["dns"]["status"] = "fail"
        res["dns"]["detail"] = f"Заглушка {local_ips[0]}" + (f" (реальный: {doh_ips[0]})" if doh_ips else "")
        res["verdict_code"] = "rf_dns"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Подмена DNS в РФ (заглушка)"
        res["verdict_desc"] = f"Локальный DNS вернул локальный/фейковый IP ({local_ips[0]}). Это DNS-блокировка провайдера или запись в hosts."
        res["can_add_bypass"] = not in_general
        return res

    res["dns"]["status"] = "ok"
    res["dns"]["detail"] = f"{local_ips[0]} ({dns_ms} ms)"

    target_ip = local_ips[0]
    sk = None
    tcp_ok = False
    tcp_err = ""
    tcp_ms = 0
    for ip in local_ips[:2]:
        target_ip = ip
        try:
            sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sk.settimeout(3.2)
            t_tcp0 = time.perf_counter()
            sk.connect((ip, 443))
            tcp_ms = max(1, int(round((time.perf_counter() - t_tcp0) * 1000.0)))
            tcp_ok = True
            break
        except ConnectionRefusedError:
            tcp_err = "refused"
            if sk:
                try: sk.close()
                except Exception: pass
            sk = None
        except ConnectionResetError:
            tcp_err = "reset"
            if sk:
                try: sk.close()
                except Exception: pass
            sk = None
        except TimeoutError:
            tcp_err = "timeout"
            if sk:
                try: sk.close()
                except Exception: pass
            sk = None
        except Exception as e:
            tcp_err = str(e)
            if sk:
                try: sk.close()
                except Exception: pass
            sk = None

    res["tcp"]["ip"] = target_ip
    if not tcp_ok or sk is None:
        res["tcp"]["status"] = "fail"
        if tcp_err == "refused":
            res["tcp"]["detail"] = f"Отклонено сервером ({target_ip}:443)"
            res["verdict_code"] = "server_err"
            res["verdict_level"] = "warn"
            res["verdict_title"] = "Сервер отклонил подключение (порт 443)"
            res["verdict_desc"] = "Пакет дошел до узла, но порт 443 закрыт или сервер временно недоступен."
        elif tcp_err == "reset":
            res["tcp"]["detail"] = f"Сброс TCP RST ({target_ip})"
            res["verdict_code"] = "rf_ip"
            res["verdict_level"] = "error"
            res["verdict_title"] = "Заблокировано в РФ (сброс TCP по IP)"
            res["verdict_desc"] = "Соединение сбрасывается еще до начала TLS. Часто это блокировка IP на ТСПУ или несовместимый метод обхода."
            res["can_add_bypass"] = not in_general
        else:
            res["tcp"]["detail"] = f"Таймаут ({target_ip}:443)"
            res["verdict_code"] = "rf_ip"
            res["verdict_level"] = "error"
            res["verdict_title"] = "Блокировка по IP в РФ или сервер лежит"
            res["verdict_desc"] = f"Узел {target_ip}:443 не ответил на TCP SYN. Это бывает при IP-блокировке провайдером (или блок IP со стороны хостера/Cloudflare)."
            res["can_add_bypass"] = not in_general
        return res

    res["tcp"]["status"] = "ok"
    res["tcp"]["ms"] = tcp_ms
    res["tcp"]["detail"] = f"Подключено ({tcp_ms} ms)"

    ctx = ssl.create_default_context()
    ctx.check_hostname = True
    tls_sk = None
    tls_ms = 0
    try:
        t_tls0 = time.perf_counter()
        sk.settimeout(3.5)
        tls_sk = ctx.wrap_socket(sk, server_hostname=host)
        tls_ms = max(1, int(round((time.perf_counter() - t_tls0) * 1000.0)))
    except ssl.SSLCertVerificationError:
        try:
            sk.close()
        except Exception:
            pass
        res["tls"]["status"] = "warn"
        res["tls"]["detail"] = "Несовпадение SSL-сертификата"
        res["verdict_code"] = "rf_dpi"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Подмена сертификата / заглушка провайдера"
        res["verdict_desc"] = "Сертификат не соответствует домену — часто это страница-заглушка провайдера РФ или проблема с системным временем."
        res["can_add_bypass"] = not in_general
        return res
    except ConnectionResetError:
        try:
            sk.close()
        except Exception:
            pass
        res["tls"]["status"] = "fail"
        res["tls"]["detail"] = "Сброс (RST) после ClientHello"
        res["verdict_code"] = "rf_dpi"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Заблокировано в РФ (ТСПУ / DPI по SNI)"
        res["verdict_desc"] = "TCP прошел, но сразу после отправки имени домена (SNI) соединение было сброшено. Это классическая блокировка DPI в РФ — добавьте домен в обход или смените метод."
        res["can_add_bypass"] = not in_general
        return res
    except (TimeoutError, ssl.SSLEOFError) as e:
        try:
            sk.close()
        except Exception:
            pass
        is_eof = isinstance(e, ssl.SSLEOFError)
        res["tls"]["status"] = "fail"
        res["tls"]["detail"] = "Обрыв EOF на TLS" if is_eof else "Таймаут после ClientHello"
        res["verdict_code"] = "rf_dpi"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Заблокировано в РФ (ТСПУ / DPI по SNI)"
        res["verdict_desc"] = "TCP-соединение установилось, но TLS-рукопожатие зависло или оборвалось на SNI. Это DPI-блокировка в РФ — обход WGo должен помочь."
        res["can_add_bypass"] = not in_general
        return res
    except Exception as e:
        try:
            sk.close()
        except Exception:
            pass
        res["tls"]["status"] = "fail"
        res["tls"]["detail"] = f"Ошибка TLS ({type(e).__name__})"
        res["verdict_code"] = "rf_dpi"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Сбой TLS (вероятно DPI в РФ)"
        res["verdict_desc"] = f"TCP прошел, но TLS оборвался с ошибкой {type(e).__name__}."
        res["can_add_bypass"] = not in_general
        return res

    res["tls"]["status"] = "ok"
    res["tls"]["ms"] = tls_ms
    res["tls"]["detail"] = f"TLS OK ({tls_ms} ms)"

    req = (
        f"GET / HTTP/1.1\r\nHost: {host}\r\n"
        f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36\r\n"
        f"Accept: text/html,application/xhtml+xml,*/*;q=0.8\r\n"
        f"Accept-Language: ru-RU,ru;q=0.9,en;q=0.8\r\n"
        f"Accept-Encoding: identity\r\nConnection: close\r\n\r\n"
    ).encode("ascii", errors="ignore")

    raw_chunks = []
    total_read = 0
    stalled_16k = False
    http_err = ""
    try:
        tls_sk.settimeout(3.0)
        tls_sk.sendall(req)
        while total_read < 24576:
            try:
                chunk = tls_sk.recv(4096)
                if not chunk:
                    break
                raw_chunks.append(chunk)
                total_read += len(chunk)
            except (TimeoutError, ConnectionResetError):
                if 1000 <= total_read <= 19500:
                    stalled_16k = True
                elif total_read == 0:
                    http_err = "timeout"
                break
    except Exception as e:
        http_err = type(e).__name__
    finally:
        try:
            tls_sk.close()
        except Exception:
            pass

    raw = b"".join(raw_chunks)
    if not raw:
        res["http"]["status"] = "fail"
        res["http"]["detail"] = "Нет HTTP-ответа после TLS"
        res["verdict_code"] = "rf_dpi"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Обрыв после TLS (фильтрация ТСПУ в РФ)"
        res["verdict_desc"] = "TLS прошел, но ответ сервера не пришел. Попробуйте сменить метод обхода DPI."
        res["can_add_bypass"] = not in_general
        return res

    head_b, _, body_b = raw.partition(b"\r\n\r\n")
    head_txt = head_b.decode("latin1", errors="ignore")
    body_txt = body_b.decode("utf-8", errors="ignore")
    first_line = head_txt.splitlines()[0] if head_txt else ""
    m = re.search(r"HTTP/\d(?:\.\d)?\s+(\d{3})", first_line)
    code = int(m.group(1)) if m else 0
    res["http"]["code"] = code

    headers_l = {}
    for ln in head_txt.splitlines()[1:]:
        if ":" in ln:
            k, v = ln.split(":", 1)
            headers_l[k.strip().lower()] = v.strip()
    server_hdr = headers_l.get("server", "")
    loc_hdr = headers_l.get("location", "")
    res["http"]["server"] = server_hdr
    combined_l = (loc_hdr + "\n" + body_txt[:8000]).lower()

    if any(mk in combined_l for mk in ISP_BLOCK_MARKERS):
        res["http"]["status"] = "fail"
        res["http"]["detail"] = f"HTTP {code} (заглушка провайдера)"
        res["verdict_code"] = "rf_dpi"
        res["verdict_level"] = "error"
        res["verdict_title"] = "Заблокировано в РФ (страница-заглушка)"
        res["verdict_desc"] = "Провайдер перенаправил запрос на страницу блокировки РКН. Добавьте домен в обход DPI."
        res["can_add_bypass"] = not in_general
        return res

    if stalled_16k:
        res["http"]["status"] = "fail"
        res["http"]["detail"] = f"HTTP {code}, обрыв на {total_read // 1024} КБ"
        res["verdict_code"] = "rf_16k"
        res["verdict_level"] = "error"
        res["verdict_title"] = "ТСПУ-обрыв в РФ (блокировка после ~16 КБ)"
        res["verdict_desc"] = "Соединение открылось, но оборвалось после передачи ~16 КБ данных. Это характерный лимит ТСПУ в РФ — добавьте домен в обход или подберите другой метод."
        res["can_add_bypass"] = not in_general
        return res

    if code == 451 or any(mk in combined_l for mk in FOREIGN_GEO_MARKERS):
        res["http"]["status"] = "warn"
        res["http"]["detail"] = f"HTTP {code} (гео-ограничение)"
        res["verdict_code"] = "foreign_geo"
        res["verdict_level"] = "warn"
        res["verdict_title"] = "Заблокировано снаружи (геоблок / санкции)"
        res["verdict_desc"] = "Соединение дошло до сервера напрямую, но сам сайт ограничивает доступ с российских IP. Обход DPI здесь не поможет — нужен VPN/прокси с зарубежным IP."
        return res

    if code == 403:
        if "cf-mitigated" in headers_l or any(mk in combined_l for mk in WAF_MARKERS):
            res["http"]["status"] = "warn"
            res["http"]["detail"] = f"HTTP 403 (WAF / {server_hdr or 'защита'})"
            res["verdict_code"] = "waf"
            res["verdict_level"] = "warn"
            res["verdict_title"] = "Защита от ботов или ограничение снаружи (HTTP 403)"
            res["verdict_desc"] = "Доступ до сервера есть (в РФ не заблокирован), но сам сайт или Cloudflare/WAF вернул 403 — в браузере может открываться нормально или требовать зарубежный IP."
            return res
        res["http"]["status"] = "warn"
        res["http"]["detail"] = f"HTTP 403 ({server_hdr or 'Forbidden'})"
        res["verdict_code"] = "foreign_geo"
        res["verdict_level"] = "warn"
        res["verdict_title"] = "Ограничение со стороны сайта (HTTP 403)"
        res["verdict_desc"] = "В РФ соединение проходит свободно, но сам сервер отвечает 403 Forbidden. Чаще всего это геоблок по IP РФ — обход DPI его не снимет."
        return res

    if code >= 500:
        res["http"]["status"] = "warn"
        res["http"]["detail"] = f"HTTP {code} (ошибка сервера)"
        res["verdict_code"] = "server_err"
        res["verdict_level"] = "warn"
        res["verdict_title"] = f"Ошибка на стороне сервера (HTTP {code})"
        res["verdict_desc"] = "Соединение прошло, но сам веб-сервер вернул внутреннюю ошибку."
        return res

    res["http"]["status"] = "ok"
    res["http"]["detail"] = f"HTTP {code} ({server_hdr or 'OK'})" if code else "Ответ получен"
    res["verdict_code"] = "ok"
    res["verdict_level"] = "ok"
    res["verdict_title"] = f"Сайт доступен ({tcp_ms} ms)"
    if in_general:
        res["verdict_desc"] = "DNS, TCP, TLS и HTTP прошли чисто. Домен есть в списке обхода WGo."
    else:
        res["verdict_desc"] = "DNS, TCP, TLS и HTTP прошли чисто — блокировок не обнаружено."
    return res

def run_system_diagnostics(bin_path, lists_path, hosts_path, winws_running, tg_running):
    results = {}

    def _chk_driver():
        needed = ["winws.exe", "WinDivert.dll", "WinDivert64.sys"]
        missing = [f for f in needed if not os.path.exists(os.path.join(bin_path, f))]
        if missing:
            return {
                "id": "driver", "title": "Драйвер WinDivert",
                "status": "error", "detail": f"Нет файлов: {', '.join(missing)}",
                "fix": None
            }
        drv_running = False
        for svc in ("WinDivert", "WinDivert14"):
            try:
                r = subprocess.run(["sc", "query", svc], capture_output=True, creationflags=0x08000000, timeout=3)
                out = (r.stdout or b"").decode("cp866", errors="ignore").upper()
                if "RUNNING" in out:
                    drv_running = True
            except Exception:
                pass
        winws_procs = []
        for p in psutil.process_iter(["name", "pid"]):
            try:
                if (p.info.get("name") or "").lower() == "winws.exe":
                    winws_procs.append(p.info["pid"])
            except Exception:
                pass
        if drv_running and not winws_procs:
            return {
                "id": "driver", "title": "Драйвер WinDivert",
                "status": "warn", "detail": "Служба зависла без winws.exe",
                "fix": "restart_driver"
            }
        if len(winws_procs) > 1:
            return {
                "id": "driver", "title": "Драйвер WinDivert",
                "status": "warn", "detail": f"Лишние копии winws.exe ({len(winws_procs)})",
                "fix": "restart_driver"
            }
        return {
            "id": "driver", "title": "Драйвер WinDivert",
            "status": "ok", "detail": "Активен" if winws_procs else "Готов к работе",
            "fix": None
        }

    def _chk_conflicts():
        dpi_found = []
        vpn_found = []
        for p in psutil.process_iter(["name"]):
            try:
                nm = (p.info.get("name") or "").lower()
                if nm in CONFLICT_DPI_EXES and CONFLICT_DPI_EXES[nm] not in dpi_found:
                    dpi_found.append(CONFLICT_DPI_EXES[nm])
                if nm in CONFLICT_VPN_EXES and CONFLICT_VPN_EXES[nm] not in vpn_found:
                    vpn_found.append(CONFLICT_VPN_EXES[nm])
            except Exception:
                pass
        sys_proxy = ""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as k:
                en, _ = winreg.QueryValueEx(k, "ProxyEnable")
                if en:
                    srv, _ = winreg.QueryValueEx(k, "ProxyServer")
                    if srv:
                        sys_proxy = str(srv)
        except Exception:
            pass
        if dpi_found:
            return {
                "id": "conflicts", "title": "Конфликты и VPN",
                "status": "error", "detail": f"Конфликт DPI: {', '.join(dpi_found)}",
                "fix": None
            }
        if vpn_found or sys_proxy:
            parts = []
            if vpn_found:
                parts.append(", ".join(vpn_found))
            if sys_proxy:
                parts.append(f"прокси {sys_proxy}")
            return {
                "id": "conflicts", "title": "Конфликты и VPN",
                "status": "warn", "detail": f"Активен: {'; '.join(parts)}",
                "fix": None
            }
        return {
            "id": "conflicts", "title": "Конфликты и VPN",
            "status": "ok", "detail": "Конфликтов нет",
            "fix": None
        }

    def _chk_dns_hosts():
        wgo_cnt = 0
        if os.path.exists(hosts_path):
            try:
                with open(hosts_path, "r", encoding="utf-8", errors="ignore") as f:
                    in_b = False
                    for ln in f:
                        st = ln.strip()
                        if st == "# --- WGo START ---":
                            in_b = True
                        elif st == "# --- WGo END ---":
                            in_b = False
                        elif in_b and st and not st.startswith("#"):
                            wgo_cnt += 1
            except Exception:
                pass
        t0 = time.perf_counter()
        stub = False
        resolved = False
        for h in ("www.youtube.com", "discord.com"):
            try:
                infos = socket.getaddrinfo(h, 443, socket.AF_INET, socket.SOCK_STREAM)
                if infos:
                    resolved = True
                    if is_bogon_or_stub_ip(infos[0][4][0]):
                        stub = True
            except Exception:
                pass
        ms = max(1, int(round((time.perf_counter() - t0) * 1000.0)))
        if stub:
            return {
                "id": "dns", "title": "DNS и hosts",
                "status": "warn", "detail": "DNS-заглушка провайдера (рекомендуется DoH)",
                "fix": "flush_dns"
            }
        if not resolved:
            return {
                "id": "dns", "title": "DNS и hosts",
                "status": "error", "detail": "DNS не отвечает",
                "fix": "flush_dns"
            }
        return {
            "id": "dns", "title": "DNS и hosts",
            "status": "ok", "detail": f"{ms} ms · hosts: {wgo_cnt}",
            "fix": "flush_dns"
        }

    def _chk_whitelist_and_services():
        ru_hosts = [("ya.ru", "/"), ("vk.com", "/"), ("gosuslugi.ru", "/"), ("mail.ru", "/")]
        foreign_hosts = [("wikipedia.org", "/"), ("python.org", "/"), ("mozilla.org", "/"), ("example.com", "/")]
        srv_hosts = [("www.youtube.com", "/generate_204"), ("discord.com", "/"), ("gateway.discord.gg", "/"), ("x.com", "/")]
        all_tasks = [("ru", h, p) for h, p in ru_hosts] + [("fg", h, p) for h, p in foreign_hosts] + [("sv", h, p) for h, p in srv_hosts]

        counts = {"ru": 0, "fg": 0, "sv": 0}
        srv_details = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
            futs = {ex.submit(quick_tls_probe, h, p, 2.6): (grp, h) for grp, h, p in all_tasks}
            for fut in concurrent.futures.as_completed(futs):
                grp, h = futs[fut]
                ok, ms, err = fut.result()
                if ok:
                    counts[grp] += 1
                if grp == "sv":
                    srv_details[h] = (ok, ms, err)

        ru_ok, fg_ok, sv_ok = counts["ru"], counts["fg"], counts["sv"]
        if ru_ok == 0 and fg_ok == 0:
            wl_item = {
                "id": "whitelist", "title": "Белые списки (ТСПУ)",
                "status": "error", "detail": "Нет сети",
                "fix": None
            }
        elif ru_ok >= 2 and fg_ok == 0:
            wl_item = {
                "id": "whitelist", "title": "Белые списки (ТСПУ)",
                "status": "error",
                "detail": f"Похоже на белые списки (РФ {ru_ok}/4 · Мир 0/4)",
                "fix": None
            }
        elif ru_ok >= 2 and fg_ok == 1:
            wl_item = {
                "id": "whitelist", "title": "Белые списки (ТСПУ)",
                "status": "warn",
                "detail": f"Жесткая фильтрация (РФ {ru_ok}/4 · Мир 1/4)",
                "fix": None
            }
        else:
            wl_item = {
                "id": "whitelist", "title": "Белые списки (ТСПУ)",
                "status": "ok",
                "detail": f"Нет (РФ {ru_ok}/4 · Мир {fg_ok}/4)",
                "fix": None
            }

        failed_names = []
        for h, label in [("www.youtube.com", "YouTube"), ("discord.com", "Discord"), ("gateway.discord.gg", "Discord Voice"), ("x.com", "X")]:
            ok, ms, _ = srv_details.get(h, (False, 0, ""))
            if not ok:
                failed_names.append(label)
        if not failed_names:
            sv_item = {
                "id": "services", "title": "Ключевые сервисы",
                "status": "ok", "detail": f"Доступны ({sv_ok}/4)",
                "fix": None
            }
        elif not winws_running:
            sv_item = {
                "id": "services", "title": "Ключевые сервисы",
                "status": "warn", "detail": f"Обход выключен ({', '.join(failed_names)})",
                "fix": "start_dpi"
            }
        else:
            sv_item = {
                "id": "services", "title": "Ключевые сервисы",
                "status": "warn", "detail": f"Нет доступа: {', '.join(failed_names)}",
                "fix": "auto_tune"
            }
        return wl_item, sv_item

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        f_drv = ex.submit(_chk_driver)
        f_cnf = ex.submit(_chk_conflicts)
        f_dns = ex.submit(_chk_dns_hosts)
        f_wl = ex.submit(_chk_whitelist_and_services)
        wl_item, sv_item = f_wl.result()
        items = [f_drv.result(), f_cnf.result(), f_dns.result(), wl_item, sv_item]

    return items

def parse_tls_sni(payload):
    if len(payload) < 43 or payload[0] != 0x16 or payload[1] != 0x03 or payload[5] != 0x01:
        return None
    try:
        pos = 43
        sid_len = payload[pos]
        pos += 1 + sid_len
        if pos + 2 > len(payload):
            return None
        cs_len = struct.unpack_from("!H", payload, pos)[0]
        pos += 2 + cs_len
        if pos + 1 > len(payload):
            return None
        cm_len = payload[pos]
        pos += 1 + cm_len
        if pos + 2 > len(payload):
            return None
        ext_total = struct.unpack_from("!H", payload, pos)[0]
        pos += 2
        end = min(len(payload), pos + ext_total)
        while pos + 4 <= end:
            ext_type, ext_len = struct.unpack_from("!HH", payload, pos)
            pos += 4
            if pos + ext_len > end:
                break
            if ext_type == 0x0000 and ext_len >= 5:
                name_type = payload[pos + 2]
                name_len = struct.unpack_from("!H", payload, pos + 3)[0]
                if name_type == 0 and pos + 5 + name_len <= end:
                    host = payload[pos + 5:pos + 5 + name_len].decode("ascii", errors="ignore").lower().strip(".")
                    if "." in host and re.match(r"^[a-z0-9.-]+$", host):
                        return host
            pos += ext_len
    except Exception:
        pass
    return None

def parse_http_host(payload):
    if not payload or len(payload) < 16:
        return None
    if not payload.startswith((b"GET ", b"POST ", b"HEAD ", b"PUT ", b"DELETE ", b"OPTIONS ", b"PATCH ")):
        return None
    try:
        head = payload[:1024].decode("latin1", errors="ignore")
        m = re.search(r"(?im)^host:\s*([a-z0-9.-]+)", head)
        if m:
            host = m.group(1).lower().strip(".")
            if "." in host and not re.match(r"^\d+\.\d+\.\d+\.\d+$", host):
                return host
    except Exception:
        pass
    return None

def _read_dns_name(buf, offset):
    labels = []
    jumped = False
    orig_next = offset
    jumps = 0
    n = len(buf)
    pos = offset
    while pos < n and jumps < 12:
        length = buf[pos]
        if length == 0:
            if not jumped:
                orig_next = pos + 1
            break
        if (length & 0xC0) == 0xC0:
            if pos + 1 >= n:
                break
            ptr = ((length & 0x3F) << 8) | buf[pos + 1]
            if not jumped:
                orig_next = pos + 2
                jumped = True
            pos = ptr
            jumps += 1
        else:
            pos += 1
            if pos + length > n:
                break
            labels.append(buf[pos:pos + length].decode("ascii", errors="ignore").lower())
            pos += length
    return ".".join(labels).strip("."), orig_next

def parse_dns_query(payload):
    if len(payload) < 17 or (payload[2] & 0x80) != 0:
        return ""
    try:
        qdcount = struct.unpack_from("!H", payload, 4)[0]
        if qdcount < 1 or qdcount > 8:
            return ""
        nm, _ = _read_dns_name(payload, 12)
        return nm if (nm and "." in nm) else ""
    except Exception:
        return ""

def parse_dns_response(payload):
    if len(payload) < 12 or (payload[2] & 0x80) == 0:
        return {}
    try:
        qdcount, ancount = struct.unpack_from("!HH", payload, 4)
        if ancount == 0 or ancount > 64:
            return {}
        pos = 12
        q_domain = ""
        for _ in range(min(qdcount, 8)):
            nm, pos = _read_dns_name(payload, pos)
            if not q_domain:
                q_domain = nm
            pos += 4
            if pos > len(payload):
                return {}
        cnames = {}
        ip_raw = []
        for _ in range(ancount):
            if pos >= len(payload):
                break
            aname, pos = _read_dns_name(payload, pos)
            if pos + 10 > len(payload):
                break
            rtype, _rclass, _ttl, rdlen = struct.unpack_from("!HHIH", payload, pos)
            pos += 10
            if pos + rdlen > len(payload):
                break
            if rtype == 5:
                target, _ = _read_dns_name(payload, pos)
                if target and aname:
                    cnames[target] = aname
            elif rtype == 1 and rdlen == 4:
                ip_str = socket.inet_ntoa(payload[pos:pos + 4])
                ip_raw.append((ip_str, aname or q_domain))
            elif rtype == 28 and rdlen == 16:
                ip_str = socket.inet_ntop(socket.AF_INET6, payload[pos:pos + 16])
                ip_raw.append((ip_str, aname or q_domain))
            pos += rdlen
        out = {}
        for ip_str, dom in ip_raw:
            cur = dom
            seen = set()
            while cur in cnames and cur not in seen:
                seen.add(cur)
                cur = cnames[cur]
            final_dom = cur or q_domain
            if final_dom and "." in final_dom:
                out[ip_str] = final_dom
        return out
    except Exception:
        return {}

def get_tcp_table_maps():
    iphlp = ctypes.WinDLL("iphlpapi")
    size = wintypes.DWORD(0)
    iphlp.GetExtendedTcpTable(None, ctypes.byref(size), False, 2, 5, 0)
    if size.value <= 0:
        return {}, {}
    buf = (ctypes.c_byte * (size.value + 4096))()
    res = iphlp.GetExtendedTcpTable(buf, ctypes.byref(size), False, 2, 5, 0)
    if res != 0:
        return {}, {}
    raw = bytes(buf)
    cnt = struct.unpack_from("<I", raw, 0)[0]
    port_to_pid = {}
    pid_to_remotes = {}
    offset = 4
    limit = len(raw)
    for _ in range(cnt):
        if offset + 24 > limit:
            break
        state, _laddr, lport, raddr, rport, pid = struct.unpack_from("<IIIIII", raw, offset)
        offset += 24
        lp = socket.ntohs(lport & 0xFFFF)
        rp = socket.ntohs(rport & 0xFFFF)
        port_to_pid[lp] = pid
        if raddr != 0 and rp > 0:
            rip = socket.inet_ntoa(struct.pack("<I", raddr))
            if not is_bogon_or_stub_ip(rip):
                pid_to_remotes.setdefault(pid, set()).add((rip, rp, state))
    return port_to_pid, pid_to_remotes

def read_windows_dns_cache():
    ip_to_dom = {}
    try:
        r = subprocess.run(
            ["ipconfig", "/displaydns"], capture_output=True,
            creationflags=0x08000000, timeout=3
        )
        txt = r.stdout.decode("cp866", errors="ignore")
        cur_name = ""
        for ln in txt.splitlines():
            s = ln.strip()
            if not s:
                continue
            if "-------" in s:
                continue
            if ":" in s:
                val = s.split(":", 1)[1].strip().lower()
                if re.match(r"^\d{1,3}(?:\.\d{1,3}){3}$", val):
                    if cur_name and "." in cur_name and not is_bogon_or_stub_ip(val):
                        ip_to_dom.setdefault(val, cur_name)
                elif "." in val and re.match(r"^[a-z0-9.-]+$", val) and not cur_name:
                    cur_name = val
            else:
                cand = s.lower().strip(".")
                if "." in cand and re.match(r"^[a-z0-9.-]+$", cand):
                    cur_name = cand
    except Exception:
        pass
    return ip_to_dom

_EXE_ICON_BGRA_CACHE = {}

class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]

class _BITMAP(ctypes.Structure):
    _fields_ = [
        ("bmType", wintypes.LONG),
        ("bmWidth", wintypes.LONG),
        ("bmHeight", wintypes.LONG),
        ("bmWidthBytes", wintypes.LONG),
        ("bmPlanes", wintypes.WORD),
        ("bmBitsPixel", wintypes.WORD),
        ("bmBits", ctypes.c_void_p),
    ]

class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]

def extract_exe_icon_bgra(exe_path):
    if not exe_path:
        return None
    key = exe_path.lower()
    if key in _EXE_ICON_BGRA_CACHE:
        return _EXE_ICON_BGRA_CACHE[key]
    res = None
    if os.path.exists(exe_path):
        try:
            shell32 = ctypes.WinDLL("shell32")
            user32 = ctypes.WinDLL("user32")
            gdi32 = ctypes.WinDLL("gdi32")
            shell32.ExtractIconExW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.HICON), ctypes.POINTER(wintypes.HICON), wintypes.UINT]
            shell32.ExtractIconExW.restype = wintypes.UINT
            user32.GetIconInfo.argtypes = [wintypes.HICON, ctypes.POINTER(_ICONINFO)]
            user32.DestroyIcon.argtypes = [wintypes.HICON]
            gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
            gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
            gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
            user32.GetDC.argtypes = [wintypes.HWND]
            user32.GetDC.restype = wintypes.HDC
            user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]

            h_large = wintypes.HICON()
            h_small = wintypes.HICON()
            cnt = shell32.ExtractIconExW(exe_path, 0, ctypes.byref(h_large), ctypes.byref(h_small), 1)
            if cnt > 0:
                hicon = h_large.value or h_small.value
                other = h_small.value if h_large.value else None
                if other:
                    user32.DestroyIcon(other)
                if hicon:
                    ii = _ICONINFO()
                    try:
                        if user32.GetIconInfo(hicon, ctypes.byref(ii)):
                            hbm = ii.hbmColor or ii.hbmMask
                            if hbm:
                                bm = _BITMAP()
                                if gdi32.GetObjectW(hbm, ctypes.sizeof(_BITMAP), ctypes.byref(bm)) > 0:
                                    w, h = bm.bmWidth, bm.bmHeight
                                    if not ii.hbmColor:
                                        h = h // 2
                                    if 0 < w <= 256 and 0 < h <= 256:
                                        bmi = _BITMAPINFOHEADER()
                                        bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
                                        bmi.biWidth = w
                                        bmi.biHeight = -h
                                        bmi.biPlanes = 1
                                        bmi.biBitCount = 32
                                        bmi.biCompression = 0
                                        buf = (ctypes.c_ubyte * (w * h * 4))()
                                        hdc = user32.GetDC(None)
                                        try:
                                            gdi32.GetDIBits(hdc, hbm, 0, h, buf, ctypes.byref(bmi), 0)
                                        finally:
                                            user32.ReleaseDC(None, hdc)
                                        raw = bytes(buf)
                                        if not any(raw[3::4]) and ii.hbmMask:
                                            arr = bytearray(raw)
                                            mbuf = (ctypes.c_ubyte * (w * h * 4))()
                                            hdc2 = user32.GetDC(None)
                                            try:
                                                gdi32.GetDIBits(hdc2, ii.hbmMask, 0, h, mbuf, ctypes.byref(bmi), 0)
                                            finally:
                                                user32.ReleaseDC(None, hdc2)
                                            for idx in range(0, len(arr), 4):
                                                arr[idx + 3] = 0 if mbuf[idx] > 128 else 255
                                            raw = bytes(arr)
                                        res = (w, h, raw)
                    finally:
                        if ii.hbmColor:
                            gdi32.DeleteObject(ii.hbmColor)
                        if ii.hbmMask:
                            gdi32.DeleteObject(ii.hbmMask)
                        user32.DestroyIcon(hicon)
        except Exception:
            res = None
    _EXE_ICON_BGRA_CACHE[key] = res
    return res

def _clean_app_display(exe_name, exe_path=""):
    low = (exe_name or "").lower()
    ep = (exe_path or "").lower()
    if low == "browser.exe" and "yandex" in ep:
        return "Яндекс Браузер"
    known = {
        "chrome.exe": "Google Chrome",
        "msedge.exe": "Microsoft Edge",
        "firefox.exe": "Firefox",
        "opera.exe": "Opera",
        "brave.exe": "Brave",
        "vivaldi.exe": "Vivaldi",
        "telegram.exe": "Telegram",
        "discord.exe": "Discord",
        "steam.exe": "Steam",
        "steamwebhelper.exe": "Steam",
        "code.exe": "VS Code",
    }
    if low in known:
        return known[low]
    base = exe_name[:-4] if low.endswith(".exe") else exe_name
    if base.islower() and len(base) > 1:
        return base.capitalize()
    return base

def list_trackable_apps():
    _, pid_to_remotes = get_tcp_table_maps()
    net_pids = set(pid_to_remotes.keys())
    self_pid = os.getpid()
    grouped = {}
    for p in psutil.process_iter(["pid", "name", "exe"]):
        try:
            pid = p.info["pid"]
            if pid == self_pid:
                continue
            name = (p.info.get("name") or "").strip()
            if not name:
                continue
            low = name.lower()
            if low in SYSTEM_NOISE_EXES:
                continue
            exe = (p.info.get("exe") or "").strip()
            entry = grouped.get(low)
            if entry is None:
                entry = {
                    "name": name,
                    "display": _clean_app_display(name, exe),
                    "exe": exe,
                    "dir": os.path.dirname(exe).lower() if exe else "",
                    "pids": set(),
                    "has_net": False
                }
                grouped[low] = entry
            elif not entry["exe"] and exe:
                entry["exe"] = exe
                entry["dir"] = os.path.dirname(exe).lower()
            entry["pids"].add(pid)
            if pid in net_pids:
                entry["has_net"] = True
        except Exception:
            pass
    items = list(grouped.values())
    items.sort(key=lambda x: (0 if x["has_net"] else 1, 0 if x["exe"] else 1, x["display"].lower()))
    for item in items:
        item["icon_bgra"] = extract_exe_icon_bgra(item.get("exe", ""))
    return items

class AppDomainTracker:
    def __init__(self, bin_path, on_domain_found, on_status=None):
        self._bin_path = bin_path
        self._on_domain_found = on_domain_found
        self._on_status = on_status
        self._running = False
        self._self_pid = os.getpid()
        self._target_exe = None
        self._target_dir = ""
        self._wd_dll = None
        self._wd_net_handle = None
        self._wd_sock_handle = None
        self._threads = []
        self._lock = threading.Lock()
        self._seen_domains = set()
        self._ip_to_domain = {}
        self._sock_pid_map = {}
        self._pid_info_cache = {}
        self._target_pids = set()
        self._last_pid_refresh = 0.0

    def is_running(self):
        return self._running

    def start(self, target_exe=None, target_dir=""):
        if self._running:
            self.stop()
        self._target_exe = target_exe.lower() if target_exe else None
        td = (target_dir or "").strip().lower()
        if td and not td.startswith((r"c:\windows", r"c:\program files\windowsapps")):
            self._target_dir = td
        else:
            self._target_dir = ""
        self._running = True
        self._seen_domains.clear()
        self._sock_pid_map.clear()
        self._ip_to_domain = read_windows_dns_cache()
        self._refresh_target_pids(force=True)

        t_sock = threading.Thread(target=self._socket_loop, daemon=True)
        t_sniff = threading.Thread(target=self._sniff_loop, daemon=True)
        t_poll = threading.Thread(target=self._poll_loop, daemon=True)
        self._threads = [t_sock, t_sniff, t_poll]
        t_sock.start()
        t_sniff.start()
        t_poll.start()

    def stop(self):
        self._running = False
        wd = self._wd_dll
        for attr in ("_wd_net_handle", "_wd_sock_handle"):
            h = getattr(self, attr, None)
            setattr(self, attr, None)
            if h and wd:
                try:
                    wd.WinDivertShutdown(ctypes.c_void_p(h), ctypes.c_int(3))
                except Exception:
                    pass
                try:
                    wd.WinDivertClose(ctypes.c_void_p(h))
                except Exception:
                    pass

    def _load_wd(self):
        if self._wd_dll is not None:
            return self._wd_dll
        dll_path = os.path.join(self._bin_path, "WinDivert.dll")
        if not os.path.exists(dll_path):
            return None
        try:
            wd = ctypes.WinDLL(dll_path)
            wd.WinDivertOpen.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int16, ctypes.c_uint64]
            wd.WinDivertOpen.restype = ctypes.c_void_p
            wd.WinDivertRecv.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(ctypes.c_uint), ctypes.c_void_p]
            wd.WinDivertRecv.restype = ctypes.c_bool
            wd.WinDivertShutdown.argtypes = [ctypes.c_void_p, ctypes.c_int]
            wd.WinDivertShutdown.restype = ctypes.c_bool
            wd.WinDivertClose.argtypes = [ctypes.c_void_p]
            wd.WinDivertClose.restype = ctypes.c_bool
            self._wd_dll = wd
            return wd
        except Exception:
            return None

    def _refresh_target_pids(self, force=False):
        now = time.monotonic()
        if not force and now - self._last_pid_refresh < 0.7:
            return
        self._last_pid_refresh = now
        new_cache = {}
        direct_pids = set()
        children_map = {}
        for p in psutil.process_iter(["pid", "ppid", "name", "exe"]):
            try:
                pid = p.info["pid"]
                ppid = p.info.get("ppid") or 0
                name = (p.info.get("name") or "").strip()
                exe = (p.info.get("exe") or "").strip()
                new_cache[pid] = (name, exe)
                children_map.setdefault(ppid, []).append(pid)
                if self._target_exe:
                    low = name.lower()
                    ex_dir = os.path.dirname(exe).lower() if exe else ""
                    if low == self._target_exe or (self._target_dir and ex_dir == self._target_dir):
                        direct_pids.add(pid)
            except Exception:
                pass
        if self._target_exe:
            stack = list(direct_pids)
            all_target = set(direct_pids)
            while stack:
                cur = stack.pop()
                for ch in children_map.get(cur, ()):
                    if ch not in all_target:
                        all_target.add(ch)
                        stack.append(ch)
            self._target_pids = all_target
        else:
            self._target_pids = set()
        self._pid_info_cache = new_cache

    def _pid_info(self, pid):
        info = self._pid_info_cache.get(pid)
        if info is None and pid and pid > 4:
            try:
                pr = psutil.Process(pid)
                nm = pr.name() or ""
                try:
                    ex = pr.exe() or ""
                except Exception:
                    ex = ""
                info = (nm, ex)
                self._pid_info_cache[pid] = info
            except Exception:
                info = ("", "")
        return info or ("", "")

    def _pid_matches(self, pid):
        if pid == self._self_pid:
            return False
        if not pid or pid <= 4:
            return self._target_exe is None
        name, exe = self._pid_info(pid)
        low = name.lower()
        if low in ("wgo.exe", "winws.exe", "winws2.exe"):
            return False
        if self._target_exe is None:
            return True
        if pid in self._target_pids or low == self._target_exe:
            return True
        if self._target_dir and exe and os.path.dirname(exe).lower() == self._target_dir:
            self._target_pids.add(pid)
            return True
        return False

    def _emit_domain(self, domain, pid, source):
        dom = normalize_domain_input(domain)
        if not dom or dom.endswith((".local", ".arpa", ".lan")):
            return
        with self._lock:
            if dom in self._seen_domains:
                return
            self._seen_domains.add(dom)
        name, exe = self._pid_info(pid) if pid else ("", "")
        proc_disp = _clean_app_display(name, exe) if name else (_clean_app_display(self._target_exe) if self._target_exe else "")
        try:
            self._on_domain_found(dom, proc_disp, exe, source)
        except Exception:
            pass

    def _socket_loop(self):
        wd = self._load_wd()
        if wd is None:
            return
        handle = None
        try:
            handle = wd.WinDivertOpen(b"true", 3, 0, 5)
            invalid = ctypes.c_void_p(-1).value
            if not handle or handle == invalid:
                return
            self._wd_sock_handle = handle
            addr_buf = (ctypes.c_ubyte * 128)()
            while self._running:
                ok = wd.WinDivertRecv(ctypes.c_void_p(handle), None, 0, None, addr_buf)
                if not ok or not self._running:
                    break
                raw = bytes(addr_buf[:80])
                pid = struct.unpack_from("<I", raw, 32)[0]
                lport, rport = struct.unpack_from("<HH", raw, 68)
                proto = raw[72]
                if pid and lport:
                    with self._lock:
                        self._sock_pid_map[(proto, lport)] = pid
                        if len(self._sock_pid_map) > 8192:
                            self._sock_pid_map.clear()
                if pid and rport and self._pid_matches(pid):
                    flags_u32 = struct.unpack_from("<I", raw, 8)[0]
                    is_v6 = bool((flags_u32 >> 20) & 1)
                    if is_v6:
                        r_words = struct.unpack_from("<4I", raw, 52)
                        rip = socket.inet_ntop(socket.AF_INET6, struct.pack("!4I", r_words[3], r_words[2], r_words[1], r_words[0]))
                    else:
                        r0 = struct.unpack_from("<I", raw, 52)[0]
                        rip = socket.inet_ntoa(struct.pack("!I", r0)) if r0 else ""
                    if rip and not is_bogon_or_stub_ip(rip):
                        with self._lock:
                            dom = self._ip_to_domain.get(rip)
                        if dom:
                            self._emit_domain(dom, pid, "SOCK")
        except Exception:
            pass
        finally:
            if handle and self._wd_sock_handle == handle:
                self._wd_sock_handle = None
                try:
                    wd.WinDivertClose(ctypes.c_void_p(handle))
                except Exception:
                    pass

    def _sniff_loop(self):
        wd = self._load_wd()
        if wd is None:
            if self._on_status:
                self._on_status("Режим DNS-кэша")
            return
        handle = None
        try:
            flt = b"(outbound and tcp and tcp.PayloadLength > 5) or (udp and (udp.SrcPort == 53 or udp.DstPort == 53) and udp.PayloadLength > 12)"
            handle = wd.WinDivertOpen(flt, 0, 500, 5)
            invalid = ctypes.c_void_p(-1).value
            if not handle or handle == invalid:
                if self._on_status:
                    self._on_status("Режим DNS-кэша")
                return
            self._wd_net_handle = handle
            if self._on_status:
                self._on_status("Поиск доменов активен")

            pkt_buf = (ctypes.c_ubyte * 4096)()
            addr_buf = (ctypes.c_ubyte * 128)()
            recv_len = ctypes.c_uint(0)

            while self._running:
                ok = wd.WinDivertRecv(ctypes.c_void_p(handle), pkt_buf, 4096, ctypes.byref(recv_len), addr_buf)
                if not ok or not self._running:
                    break
                n = recv_len.value
                if n < 28:
                    continue
                data = bytes(pkt_buf[:n])
                ver = data[0] >> 4
                if ver == 4:
                    ihl = (data[0] & 0x0F) * 4
                    if ihl < 20 or n <= ihl:
                        continue
                    proto = data[9]
                elif ver == 6:
                    if n <= 40:
                        continue
                    ihl = 40
                    proto = data[6]
                else:
                    continue

                if proto == 17 and n > ihl + 8:
                    src_port, dst_port = struct.unpack_from("!HH", data, ihl)
                    if src_port == 53:
                        mapped = parse_dns_response(data[ihl + 8:])
                        if mapped:
                            with self._lock:
                                self._ip_to_domain.update(mapped)
                            if self._target_exe is None:
                                for d_val in set(mapped.values()):
                                    self._emit_domain(d_val, 0, "DNS")
                    elif dst_port == 53:
                        q_dom = parse_dns_query(data[ihl + 8:])
                        if q_dom:
                            with self._lock:
                                pid = self._sock_pid_map.get((17, src_port), 0)
                            if self._pid_matches(pid):
                                self._emit_domain(q_dom, pid, "DNS")
                elif proto == 6 and n > ihl + 20:
                    src_port, _dst_port = struct.unpack_from("!HH", data, ihl)
                    tcp_hlen = ((data[ihl + 12] >> 4) & 0x0F) * 4
                    if tcp_hlen < 20 or n <= ihl + tcp_hlen:
                        continue
                    payload = data[ihl + tcp_hlen:]
                    host = parse_tls_sni(payload)
                    src_tag = "SNI"
                    if not host:
                        host = parse_http_host(payload)
                        src_tag = "HTTP"
                    if host:
                        with self._lock:
                            pid = self._sock_pid_map.get((6, src_port))
                        if not pid:
                            port_map, _ = get_tcp_table_maps()
                            pid = port_map.get(src_port)
                        if self._pid_matches(pid):
                            self._emit_domain(host, pid, src_tag)
        except Exception:
            if self._on_status and self._running:
                self._on_status("Режим DNS-кэша")
        finally:
            if handle and self._wd_net_handle == handle:
                self._wd_net_handle = None
                try:
                    wd.WinDivertClose(ctypes.c_void_p(handle))
                except Exception:
                    pass

    def _poll_loop(self):
        last_dns_sync = time.monotonic()
        while self._running:
            try:
                self._refresh_target_pids(force=False)
                now = time.monotonic()
                if now - last_dns_sync >= 2.5:
                    last_dns_sync = now
                    fresh = read_windows_dns_cache()
                    if fresh:
                        with self._lock:
                            for ip, dom in fresh.items():
                                self._ip_to_domain.setdefault(ip, dom)
                _, pid_to_remotes = get_tcp_table_maps()
                for pid, remotes in pid_to_remotes.items():
                    if not self._pid_matches(pid):
                        continue
                    for rip, _rp, _st in remotes:
                        with self._lock:
                            dom = self._ip_to_domain.get(rip)
                        if dom:
                            self._emit_domain(dom, pid, "DNS")
            except Exception:
                pass
            time.sleep(0.3)
