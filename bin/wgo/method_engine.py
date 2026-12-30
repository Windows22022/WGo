import base64
import concurrent.futures
import json
import math
import os
import random
import re
import socket
import subprocess
import threading
import time
import zlib
from urllib.parse import urlparse

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_B62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"

_ZDICT = (
    '--wf-tcp=80,443,2053,2083,2087,2096,8443,%GameFilter% '
    '--wf-udp=443,19294-19344,50000-65535,%GameFilter% '
    '--filter-udp=443 --hostlist="%LISTS%list-google.txt" --dpi-desync=fake --dpi-desync-repeats=6 --dpi-desync-fake-quic="%BIN%quic_initial_www_google_com.bin" --new '
    '--filter-udp=443 --hostlist="%LISTS%list-cf.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-repeats=6 --dpi-desync-fake-quic="%BIN%quic_initial_lemana_pro.bin" --new '
    '--filter-udp=443 --hostlist="%LISTS%list-general.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-repeats=4 --dpi-desync-fake-quic="%BIN%quic_initial_www_google_com.bin" --new '
    '--filter-tcp=443 --hostlist="%LISTS%list-google.txt" --ip-id=zero '
    '--filter-tcp=80,443 --hostlist="%LISTS%list-cf.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" '
    '--filter-tcp=80,443 --hostlist="%LISTS%list-general.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" '
    '--filter-udp=443 --ipset="%LISTS%ipset-all.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-repeats=4 --dpi-desync-fake-quic="%BIN%quic_initial_www_google_com.bin" --new '
    '--filter-tcp=80,443,%GameFilter% --ipset="%LISTS%ipset-all.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" '
    '--filter-udp=19294-19344,50000-65535 --filter-l7=discord,stun,unknown --dpi-desync=fake --dpi-desync-any-protocol=1 --dpi-desync-cutoff=d2 --dpi-desync-repeats=2 --dpi-desync-fake-discord="%BIN%stun.bin" --dpi-desync-fake-stun="%BIN%stun.bin" --dpi-desync-fake-unknown-udp="%BIN%stun.bin" --new '
    '--filter-udp=19294-19344,50000-65535 --filter-l7=discord,stun,unknown --dpi-desync=fake --dpi-desync-any-protocol=1 --dpi-desync-cutoff=d2 --dpi-desync-repeats=3 --dpi-desync-fake-discord="%BIN%ACTIVE_DISCORD_UDP.bin" --dpi-desync-fake-stun="%BIN%ACTIVE_DISCORD_UDP.bin" --dpi-desync-fake-unknown-udp="%BIN%ACTIVE_DISCORD_UDP.bin" --new '
    '--filter-udp=%GameFilter% --ipset="%LISTS%ipset-all.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-autottl=2 --dpi-desync-repeats=2 --dpi-desync-any-protocol=1 --dpi-desync-fake-unknown-udp="%BIN%stun.bin" --dpi-desync-cutoff=d2 --new '
    '--filter-udp=%GameFilter% --ipset="%LISTS%ipset-all.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-autottl=2 --dpi-desync-repeats=2 --dpi-desync-any-protocol=1 --dpi-desync-cutoff=d2 --new '
    '--filter-tcp=2053,2083,2087,2096,8443 --hostlist-domains=discord.media '
    '--dpi-desync=fake,multisplit --dpi-desync=fake,multidisorder --dpi-desync=fake,fakedsplit --dpi-desync=fake,fakeddisorder --dpi-desync=fake,hostfakesplit --dpi-desync=syndata,fake,'
    '--dpi-desync-split-pos=1,midsld --dpi-desync-split-pos=2,sniext+1 --dpi-desync-split-seqovl=652 --dpi-desync-split-seqovl=679 --dpi-desync-split-seqovl=681 --dpi-desync-split-seqovl-pattern="%BIN%tls_clienthello_'
    '--dpi-desync-fakedsplit-pattern=0x00 --dpi-desync-fooling=ts --dpi-desync-fooling=badseq --dpi-desync-fooling=datanoack --dpi-desync-fooling=ts,md5sig '
    '--dpi-desync-badseq-increment=-10000 --dpi-desync-badack-increment=-66000 --dpi-desync-autottl=1:3-12 --dpi-desync-autottl=2:3-20 --dpi-desync-repeats=6 '
    '--dpi-desync-fake-tls="%BIN%tls_clienthello_www_google_com.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_www_sferum_ru.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_sochi_park.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_max_ru.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_steamstatic_com.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_4pda_to.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_awswaf_com.bin" --dpi-desync-fake-tls="%BIN%tls_clienthello_steam_chat_com.bin" '
    '--dpi-desync-fake-tls-mod=rnd,dupsid --dpi-desync-fake-tls-mod=rnd,dupsid,padencap --dpi-desync-fake-tls-mod=rnd,dupsid,sni=www.google.com --dpi-desync-fake-tls-mod=rnd,rndsni,dupsid '
    '--dpi-desync-fake-http="%BIN%tls_clienthello_ --dpi-desync-hostfakesplit-midhost=midsld --dpi-desync-hostfakesplit-mod=host=www.google.com,altorder=1 '
    '--wssize=1:6 --wssize-cutoff=n2 --dpi-desync-fake-syndata="%BIN%tls_clienthello_ --dpi-desync-fake-quic="%BIN%quic_initial_ stun2.bin'
).encode("utf-8")

def _b62_encode(data):
    if not data:
        return ""
    lead = 0
    for b in data:
        if b == 0:
            lead += 1
        else:
            break
    n = int.from_bytes(data, "big")
    out = []
    while n > 0:
        n, r = divmod(n, 62)
        out.append(_B62[r])
    return ("0" * lead) + "".join(reversed(out))

def _b62_decode(text):
    lead = 0
    for c in text:
        if c == "0":
            lead += 1
        else:
            break
    n = 0
    for c in text:
        idx = _B62.find(c)
        if idx < 0:
            raise ValueError("Недопустимый символ в коде")
        n = n * 62 + idx
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return (b"\x00" * lead) + raw

def sanitize_method_name(name, fallback="Свой метод"):
    cleaned = re.sub(r"[\r\n\t'\"]+", " ", str(name or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)[:36].strip()
    return cleaned or fallback

def make_unique_method_name(base_name, existing):
    base = sanitize_method_name(base_name)
    if base not in existing:
        return base
    i = 2
    while f"{base} {i}" in existing:
        i += 1
    return f"{base} {i}"

def validate_winws_args(args):
    s = re.sub(r"[\r\n]+", " ", str(args or "")).strip()
    if len(s) < 10:
        return ""
    if not any(tok in s for tok in ("--dpi-desync", "--wf-tcp", "--filter-tcp", "--filter-udp")):
        return ""
    return s

def encode_method_code(name, args):
    clean_name = sanitize_method_name(name)
    clean_args = validate_winws_args(args)
    if not clean_args:
        raise ValueError("Пустые параметры метода")
    raw = (clean_name + "\n" + clean_args).encode("utf-8")
    co = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY, _ZDICT)
    comp = co.compress(raw) + co.flush()
    return "WGO-" + _b62_encode(comp)

def decode_method_code(raw_text):
    s = str(raw_text or "").strip()
    if not s:
        raise ValueError("Вставьте код или строку метода")

    compact = re.sub(r"\s+", "", s)
    if compact.startswith("WGO-"):
        body = compact[4:]
        if not body:
            raise ValueError("Пустой код WGO")
        comp = _b62_decode(body)
        do = zlib.decompressobj(-15, _ZDICT)
        data = (do.decompress(comp) + do.flush()).decode("utf-8")
        if "\n" not in data:
            raise ValueError("Поврежденный код WGO")
        name, args = data.split("\n", 1)
        clean_args = validate_winws_args(args)
        if not clean_args:
            raise ValueError("Некорректные параметры метода")
        return sanitize_method_name(name), clean_args

    if compact.startswith("WGO1-"):
        body = compact[5:]
        body += "=" * (-len(body) % 4)
        comp = base64.urlsafe_b64decode(body.encode("ascii"))
        obj = json.loads(zlib.decompress(comp).decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("Поврежденный код WGO1")
        clean_args = validate_winws_args(obj.get("a", ""))
        if not clean_args:
            raise ValueError("Некорректные параметры метода")
        return sanitize_method_name(obj.get("n", "Импорт")), clean_args

    first_line = s.splitlines()[0].strip()
    if first_line and first_line[0] in ("'", '"'):
        q = first_line[0]
        parts = first_line[1:].split(q, 1)
        if len(parts) == 2:
            clean_args = validate_winws_args(parts[1])
            if clean_args:
                return sanitize_method_name(parts[0]), clean_args

    clean_args = validate_winws_args(s)
    if clean_args:
        return "Импорт", clean_args

    raise ValueError("Не удалось распознать код метода")

def summarize_method_args(args):
    s = str(args or "")
    desyncs = []
    for m in re.finditer(r"--dpi-desync=([^\s]+)", s):
        val = m.group(1)
        if val != "fake" and val not in desyncs:
            desyncs.append(val)
    foolings = []
    for m in re.finditer(r"--dpi-desync-fooling=([^\s]+)", s):
        val = m.group(1)
        if val not in foolings:
            foolings.append(val)
    if not foolings:
        m_auto = re.search(r"--dpi-desync-autottl=([^\s]+)", s)
        if m_auto:
            foolings.append(f"autottl={m_auto.group(1)}")
        else:
            m_ttl = re.search(r"--dpi-desync-ttl=([^\s]+)", s)
            if m_ttl:
                foolings.append(f"ttl={m_ttl.group(1)}")
    parts = []
    if desyncs:
        parts.append(desyncs[0] if len(desyncs) == 1 else f"{desyncs[0]} (+{len(desyncs) - 1})")
    if foolings:
        parts.append(foolings[0])
    if "list-cf.txt" in s:
        parts.append("3 канала")
    return " · ".join(parts) if parts else "Параметры winws"

def load_methods_file(filepath):
    out = {}
    if not filepath or not os.path.exists(filepath):
        return out
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                st = line.strip()
                if not st or st[0] not in ("'", '"'):
                    continue
                q = st[0]
                parts = st[1:].split(q, 1)
                if len(parts) == 2:
                    k = sanitize_method_name(parts[0])
                    v = parts[1].strip()
                    if k and v:
                        out[k] = v
    except Exception:
        pass
    return out

def save_methods_file(filepath, methods_dict):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    lines = []
    for k, v in methods_dict.items():
        ck = sanitize_method_name(k)
        cv = re.sub(r"[\r\n]+", " ", str(v or "")).strip()
        if ck and cv:
            lines.append(f"'{ck}' {cv}")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(("\n".join(lines) + "\n") if lines else "")

DEFAULT_DOMAINS = [
    "www.youtube.com", "i.ytimg.com", "jnn-pa.googleapis.com", "redirector.googlevideo.com",
    "lh3.googleusercontent.com", "discord.com", "discord.gg", "gateway.discord.gg",
    "cdn.discordapp.com", "cloudflare.com", "pastebin.com", "modrinth.com",
    "printables.com", "thingiverse.com", "raw.githubusercontent.com",
    "soundcloud.com", "roblox.com"
]

YT_HINTS = ("youtube", "youtu.be", "googlevideo", "ytimg", "ggpht", "googleapis", "googleusercontent")
CF_HINTS = (
    "discord", "cloudflare", "pastebin.com", "modrinth.com", "curseforge.com",
    "printables.com", "thingiverse.com", "createmod.com", "classiccounter.cc",
    "scope.gg", "aternos.org", "juniper.bot", "7tv.", "betterttv.net", "frankerfacez.com",
    "x.com", "twitter.com", "twimg.com", "t.co"
)
CANDIDATE_GGC_NODES = [
    "rr2---sn-5uxa-p5ge.googlevideo.com",
    "rr4---sn-5uxa-p5ge.googlevideo.com",
    "rr6---sn-ug5onuxaxjvh-n8v6.googlevideo.com",
    "rr1---sn-5uxa-p5ge.googlevideo.com"
]
SPECIAL_TARGETS = {
    "www.youtube.com": ("YouTube", "https://www.youtube.com", 131072),
    "i.ytimg.com": ("YT Media", "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg", 131072),
    "redirector.googlevideo.com": ("GGC Redirect", "https://redirector.googlevideo.com/report_mapping", 0),
    "jnn-pa.googleapis.com": ("YT API", "https://jnn-pa.googleapis.com", 0),
    "lh3.googleusercontent.com": ("YT Avatars", "https://lh3.googleusercontent.com", 0),
    "discord.com": ("Discord", "https://discord.com", 32768),
    "gateway.discord.gg": ("Discord GW", "https://gateway.discord.gg", 0),
    "cloudflare.com": ("Cloudflare", "https://www.cloudflare.com", 16384),
    "modrinth.com": ("Modrinth", "https://modrinth.com", 32768),
    "pastebin.com": ("Pastebin", "https://pastebin.com", 16384),
    "printables.com": ("Printables", "https://printables.com", 16384),
    "thingiverse.com": ("Thingiverse", "https://www.thingiverse.com", 16384),
    "soundcloud.com": ("SoundCloud", "https://soundcloud.com", 32768),
    "roblox.com": ("Roblox", "https://www.roblox.com", 16384),
    "assetdelivery.roblox.com": ("Roblox Assets", "https://assetdelivery.roblox.com/v1/asset/?id=1818", 65536),
    "fts.rbxcdn.com": ("Roblox CDN", "https://fts.rbxcdn.com/", 0),
    "tr.rbxcdn.com": ("Roblox Thumbs", "https://tr.rbxcdn.com/", 0),
    "clientsettingscdn.roblox.com": ("Roblox Config", "https://clientsettingscdn.roblox.com/v2/client-version/WindowsPlayer", 0)
}

DESYNC_MODES = [
    "fake,multisplit", "fake,multidisorder", "fake,fakedsplit", "fake,fakeddisorder",
    "fake,hostfakesplit", "syndata,multisplit", "syndata,multidisorder",
    "syndata,fakedsplit", "syndata,fakeddisorder", "syndata,hostfakesplit",
    "syndata,fake,multisplit", "syndata,fake,multidisorder",
    "syndata,fake,fakeddisorder", "syndata,fake,hostfakesplit",
    "multisplit", "multidisorder", "hostfakesplit"
]
SPLIT_POSITIONS = [
    "1", "2", "1,midsld", "2,midsld", "1,sniext+1", "2,sniext+1",
    "2,endhost-1", "midsld", "sniext+1", "1,midsld,endhost-1"
]
FOOLING_MODES = [
    "ts", "badseq", "badseq_ack", "md5sig", "ts,md5sig", "badseq,md5sig",
    "ts,badseq", "datanoack", "badsum", "autottl", "autottl_wide", "autottl_deep", "ttl"
]
REPEATS_LIST = [2, 3, 4, 6, 8, 10]
SEQOVL_LIST = [0, 2, 336, 568, 652, 679, 681]
BADSEQ_INC_LIST = [-10000, -1000, -2, 2, 1000, 10000, 10000000]
TTL_LIST = [2, 3, 4, 5, 6, 7]
TLS_MOD_LIST = [
    "none", "rnd,dupsid", "rnd,dupsid,sni", "rnd,dupsid,padencap",
    "rnd,rndsni,dupsid", "rnd,rndsni,dupsid,padencap", "sni_only"
]
FAKE_HOSTS = ["www.google.com", "www.sferum.ru", "ya.ru", "vk.com", "mail.ru", "ozon.ru", "max.ru"]
ALTORDER_LIST = [0, 1, 2, 3]
BRANCHES = ("yt", "cf", "gen")

_DNS_HOOK_LOCK = threading.Lock()
_DNS_ORIG_GETADDRINFO = socket.getaddrinfo
_DNS_ACTIVE_SCOPES = {}
_DNS_HOOK_INSTALLED = False

def _udp_dns_resolve_all(host, server="77.88.8.8", timeout=1.2):
    tid = random.randint(0, 65535)
    header = tid.to_bytes(2, "big") + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
    qname = b"".join(bytes([len(p)]) + p.encode("ascii") for p in host.split(".")) + b"\x00"
    packet = header + qname + b"\x00\x01\x00\x01"
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(timeout)
    ips = []
    try:
        s.sendto(packet, (server, 53))
        data, _ = s.recvfrom(512)
        if len(data) < 12:
            return []
        ancount = int.from_bytes(data[6:8], "big")
        offset = 12
        while offset < len(data) and data[offset] != 0:
            offset += data[offset] + 1
        offset += 5
        for _ in range(ancount):
            while offset < len(data):
                ln = data[offset]
                if ln == 0:
                    offset += 1
                    break
                if (ln & 0xC0) == 0xC0:
                    offset += 2
                    break
                offset += ln + 1
            if offset + 10 > len(data):
                break
            rtype = int.from_bytes(data[offset:offset + 2], "big")
            rdlen = int.from_bytes(data[offset + 8:offset + 10], "big")
            offset += 10
            if rtype == 1 and rdlen == 4 and offset + 4 <= len(data):
                ip = ".".join(str(b) for b in data[offset:offset + 4])
                if ip not in ips:
                    ips.append(ip)
            offset += rdlen
    except Exception:
        return ips
    finally:
        s.close()
    return ips

def _scoped_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    cache = _DNS_ACTIVE_SCOPES.get(threading.get_ident())
    if cache is not None and isinstance(host, str) and any(c.isalpha() for c in host):
        ips = cache.get(host)
        if ips:
            out = []
            for ip in ips:
                out.extend(_DNS_ORIG_GETADDRINFO(ip, port, socket.AF_INET, type, proto, flags))
            if out:
                return out
        try:
            res = _DNS_ORIG_GETADDRINFO(host, port, socket.AF_INET, type, proto, flags)
            if res:
                cache[host] = list(dict.fromkeys(r[4][0] for r in res))
                return res
        except socket.gaierror:
            for srv in ("77.88.8.8", "8.8.8.8", "1.1.1.1"):
                ips = _udp_dns_resolve_all(host, srv)
                if ips:
                    cache[host] = ips
                    out = []
                    for ip in ips:
                        out.extend(_DNS_ORIG_GETADDRINFO(ip, port, socket.AF_INET, type, proto, flags))
                    return out
            raise
    return _DNS_ORIG_GETADDRINFO(host, port, family, type, proto, flags)

def _install_dns_hook():
    global _DNS_HOOK_INSTALLED
    with _DNS_HOOK_LOCK:
        if not _DNS_HOOK_INSTALLED:
            socket.getaddrinfo = _scoped_getaddrinfo
            _DNS_HOOK_INSTALLED = True

def _tcp_probe_ip(ip, port=443, timeout=1.3):
    t0 = time.perf_counter()
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((ip, port))
        return True, int((time.perf_counter() - t0) * 1000)
    except Exception:
        return False, 9999
    finally:
        try:
            s.close()
        except Exception:
            pass

def _make_dna(desync, pos="1,midsld", fooling="ts", repeats=6, seqovl=0, badseq_inc=-10000,
              ttl=4, bin_file="", tls_mod="none", fake_host="www.google.com",
              wssize="", midhost=False, altorder=1, faked_pat=False, ts_inc=0):
    return {
        "desync": desync, "pos": pos, "fooling": fooling, "repeats": repeats,
        "seqovl": seqovl, "badseq_inc": badseq_inc, "ttl": ttl, "bin_file": bin_file,
        "tls_mod": tls_mod, "fake_host": fake_host, "wssize": wssize,
        "midhost": midhost, "altorder": altorder, "faked_pat": faked_pat, "ts_inc": ts_inc
    }

class StrategyGenerator:
    def __init__(self, base_path, bin_path, lists_path, mode="full", on_event=None,
                 stop_winws_fn=None, manage_hosts_fn=None):
        self.base_path = base_path
        self.bin_path = bin_path
        self.lists_path = lists_path
        self.winws_exe = os.path.join(bin_path, "winws.exe")
        self.mode = mode if mode in ("fast", "full") else "full"
        self.on_event = on_event
        self._stop_winws_fn = stop_winws_fn
        self._manage_hosts_fn = manage_hosts_fn
        self._stop_event = threading.Event()
        self._proc_lock = threading.Lock()
        self._active_proc = None
        self._dns_cache = {}
        self._gene_stats = {b: {} for b in BRANCHES}
        self._pair_stats = {b: {} for b in BRANCHES}
        self._branch_trials = {b: 0 for b in BRANCHES}
        self._available_bins = self._scan_bins()
        self.yt_targets = []
        self.cf_targets = []
        self.gen_targets = []
        _install_dns_hook()

    def stop(self):
        self._stop_event.set()
        self._kill_active_proc()

    def is_stopped(self):
        return self._stop_event.is_set()

    def _emit(self, payload):
        if self.on_event:
            try:
                self.on_event(payload)
            except Exception:
                pass

    def _scan_bins(self):
        if not os.path.exists(self.bin_path):
            return []
        return sorted(f for f in os.listdir(self.bin_path) if f.startswith("tls_clienthello_") and f.endswith(".bin"))

    def _pick_bin(self, hint=""):
        if not self._available_bins:
            return ""
        if hint:
            for f in self._available_bins:
                if hint in f:
                    return f
        return self._available_bins[0]

    def _get_bin_size(self, fname):
        if not fname or fname in ("0x00000000", "!"):
            return 0
        p = os.path.join(self.bin_path, fname)
        return os.path.getsize(p) if os.path.exists(p) else 0

    def _load_domain_set(self, fpath):
        res = []
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    d = line.strip().lower().lstrip("^")
                    if d and not d.startswith("#"):
                        res.append(d)
        return res

    def _domain_matches(self, host, patterns):
        for p in patterns:
            if host == p or host.endswith("." + p):
                return True
        return False

    def _ensure_list_coverage(self):
        list_google = os.path.join(self.lists_path, "list-google.txt")
        list_general = os.path.join(self.lists_path, "list-general.txt")
        list_cf = os.path.join(self.lists_path, "list-cf.txt")
        if os.path.exists(list_google):
            try:
                cur = self._load_domain_set(list_google)
                need = [d for d in ("googleusercontent.com", "ggpht.com", "gstatic.com") if d not in cur]
                if need:
                    with open(list_google, "a", encoding="utf-8") as f:
                        f.write("\n" + "\n".join(need) + "\n")
            except Exception:
                pass
        if os.path.exists(list_general):
            try:
                cur = self._load_domain_set(list_general)
                need = [d for d in ("roblox.com", "rbxcdn.com", "robloxcdn.com") if d not in cur]
                if need:
                    with open(list_general, "a", encoding="utf-8") as f:
                        f.write("\n" + "\n".join(need) + "\n")
            except Exception:
                pass
        if not os.path.exists(list_cf):
            try:
                cf_defaults = [
                    "discord.com", "discord.gg", "discord.media", "discord.app", "discord.co",
                    "discord.design", "discord.dev", "discord.gift", "discord.gifts", "discord.new",
                    "discord.store", "discord.status", "discord-activities.com", "discordactivities.com",
                    "discordapp.com", "discordapp.net", "discordcdn.com", "discordmerch.com",
                    "discordpartygames.com", "discordsays.com", "discordsez.com", "discordstatus.com",
                    "dis.gd", "cloudflare.com", "cloudflare-ech.com", "encryptedsni.com",
                    "cloudflareaccess.com", "cloudflareapps.com", "cloudflarebolt.com",
                    "cloudflareclient.com", "cloudflareinsights.com", "cloudflareok.com",
                    "cloudflarepartners.com", "cloudflareportal.com", "cloudflarepreview.com",
                    "cloudflareresolve.com", "cloudflaressl.com", "cloudflarestatus.com",
                    "cloudflarestorage.com", "cloudflarestream.com", "cloudflaretest.com",
                    "pastebin.com", "modrinth.com", "curseforge.com", "printables.com",
                    "thingiverse.com", "createmod.com", "classiccounter.cc", "scope.gg",
                    "aternos.org", "juniper.bot", "7tv.app", "7tv.io", "betterttv.net",
                    "frankerfacez.com", "ffzap.com", "x.com", "twitter.com", "twimg.com", "t.co"
                ]
                os.makedirs(self.lists_path, exist_ok=True)
                with open(list_cf, "w", encoding="utf-8") as f:
                    f.write("\n".join(cf_defaults) + "\n")
            except Exception:
                pass

    def _load_targets(self):
        self._ensure_list_coverage()
        cf_pat = self._load_domain_set(os.path.join(self.lists_path, "list-cf.txt"))
        g_pat = self._load_domain_set(os.path.join(self.lists_path, "list-google.txt"))
        ping_file = os.path.join(self.lists_path, "list-ping.txt")
        if not os.path.exists(ping_file):
            ping_file = os.path.join(self.base_path, "list-ping.txt")

        raw_domains = []
        if os.path.exists(ping_file):
            with open(ping_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    d = line.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
                    if d and not d.startswith("#") and d not in raw_domains:
                        raw_domains.append(d)
        if not raw_domains:
            raw_domains = list(DEFAULT_DOMAINS)

        for req in ("www.youtube.com", "i.ytimg.com", "lh3.googleusercontent.com", "gateway.discord.gg", "assetdelivery.roblox.com", "fts.rbxcdn.com"):
            if req not in raw_domains:
                raw_domains.insert(0, req)

        yt_list, cf_list, gen_list = [], [], []
        for d in raw_domains:
            item = SPECIAL_TARGETS.get(d, (d, f"https://{d}", 0))
            if self._domain_matches(d, g_pat) or any(h in d for h in YT_HINTS):
                yt_list.append(item)
            elif self._domain_matches(d, cf_pat) or any(h in d for h in CF_HINTS):
                cf_list.append(item)
            else:
                gen_list.append(item)
        self.yt_targets = yt_list
        self.cf_targets = cf_list
        self.gen_targets = gen_list

    def _warmup_dns(self):
        all_targets = self.yt_targets + self.cf_targets + self.gen_targets
        ok_cnt = 0
        bad_names = []
        resolved_map = {}

        def _resolve(name, url):
            host = urlparse(url).hostname
            ips = []
            for _ in range(2):
                if self.is_stopped():
                    return name, host, []
                try:
                    res = _DNS_ORIG_GETADDRINFO(host, 443, socket.AF_INET, socket.SOCK_STREAM)
                    if res:
                        ips = list(dict.fromkeys(r[4][0] for r in res))
                        break
                except Exception:
                    time.sleep(0.1)
            if not ips and not self.is_stopped():
                for srv in ("77.88.8.8", "8.8.8.8", "1.1.1.1"):
                    ips = _udp_dns_resolve_all(host, srv)
                    if ips:
                        break
            return name, host, ips

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(28, max(1, len(all_targets)))) as ex:
            futs = [ex.submit(_resolve, n, u) for n, u, _ in all_targets]
            for f in concurrent.futures.as_completed(futs):
                n, host, ips = f.result()
                if ips:
                    ok_cnt += 1
                    resolved_map[host] = ips
                else:
                    bad_names.append(n)

        if self.is_stopped():
            return ok_cnt, len(all_targets)

        unique_ips = []
        for ips in resolved_map.values():
            if len(ips) > 1:
                for ip in ips[:6]:
                    if ip not in unique_ips:
                        unique_ips.append(ip)

        ip_scores = {}
        if unique_ips:
            def _probe(ip):
                ok, ms = _tcp_probe_ip(ip, 443, timeout=1.1)
                return ip, (0 if ok else 1, ms)
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(36, len(unique_ips))) as ex:
                for ip, sc in ex.map(_probe, unique_ips):
                    ip_scores[ip] = sc

        for host, ips in resolved_map.items():
            if len(ips) > 1:
                checked = sorted([(ip_scores.get(ip, (1, 9999)), ip) for ip in ips[:6]], key=lambda x: x[0])
                good = [ip for (fl, _), ip in checked if fl == 0]
                self._dns_cache[host] = good[:2] if good else ips[:1]
            else:
                self._dns_cache[host] = ips[:1]

        if bad_names:
            bad_set = set(bad_names)
            self.yt_targets = [t for t in self.yt_targets if t[0] not in bad_set]
            self.cf_targets = [t for t in self.cf_targets if t[0] not in bad_set]
            self.gen_targets = [t for t in self.gen_targets if t[0] not in bad_set]

        existing_yt_hosts = {urlparse(u).hostname for _, u, _ in self.yt_targets}
        for ggc_host in CANDIDATE_GGC_NODES:
            if self.is_stopped() or ggc_host in existing_yt_hosts:
                continue
            try:
                res = _DNS_ORIG_GETADDRINFO(ggc_host, 443, socket.AF_INET, socket.SOCK_STREAM)
                if res:
                    ip = res[0][4][0]
                    ok, _ = _tcp_probe_ip(ip, 443, timeout=1.4)
                    if ok:
                        self._dns_cache[ggc_host] = [ip]
                        self.yt_targets.append(("GGC Node", f"https://{ggc_host}/generate_204", 0))
                        break
            except Exception:
                pass
        return ok_cnt, len(all_targets)

    def _build_seeds(self):
        pb = self._pick_bin
        all_seeds = [
            _make_dna("fake,multisplit", pos="2,sniext+1", fooling="ts", repeats=6, seqovl=679, bin_file=pb("google"), tls_mod="rnd,dupsid"),
            _make_dna("fake,multisplit", pos="1,midsld", fooling="ts", repeats=6, seqovl=652, bin_file=pb("sferum"), tls_mod="rnd,dupsid"),
            _make_dna("fake,multisplit", pos="1", fooling="ts,md5sig", repeats=8, seqovl=681, bin_file=pb("google"), tls_mod="none"),
            _make_dna("fake,multisplit", pos="1,midsld", fooling="badseq", repeats=6, seqovl=652, badseq_inc=-10000, bin_file=pb("google"), tls_mod="rnd,dupsid"),
            _make_dna("fake,multisplit", pos="2,sniext+1", fooling="badseq", repeats=6, seqovl=679, badseq_inc=-2, bin_file=pb("max"), tls_mod="rnd,dupsid,padencap"),
            _make_dna("fake,multidisorder", pos="1,midsld", fooling="badseq", repeats=6, badseq_inc=-10000, bin_file=pb("steam_chat"), tls_mod="rnd,dupsid", wssize="1:6"),
            _make_dna("fake,multidisorder", pos="1,midsld", fooling="ts", repeats=6, seqovl=568, bin_file=pb("google"), tls_mod="rnd,dupsid,sni", fake_host="www.google.com"),
            _make_dna("fake,fakedsplit", pos="1,midsld", fooling="ts", repeats=6, bin_file=pb("sferum"), tls_mod="rnd,dupsid,sni", fake_host="www.sferum.ru", faked_pat=True),
            _make_dna("fake,fakedsplit", pos="1,midsld", fooling="badseq", repeats=6, badseq_inc=10000, bin_file=pb("4pda"), tls_mod="rnd,dupsid,padencap", faked_pat=True),
            _make_dna("fake,fakeddisorder", pos="1,midsld", fooling="ts", repeats=6, bin_file=pb("sochi"), tls_mod="rnd,dupsid", faked_pat=True),
            _make_dna("fake,fakeddisorder", pos="1,midsld", fooling="badseq", repeats=6, badseq_inc=-10000, bin_file=pb("max"), tls_mod="rnd,dupsid", fake_host="max.ru", faked_pat=True),
            _make_dna("fake,fakeddisorder", pos="1,midsld", fooling="datanoack", repeats=4, bin_file=pb("max"), tls_mod="rnd,dupsid", fake_host="ozon.ru"),
            _make_dna("fake,fakeddisorder", pos="2,endhost-1", fooling="badseq_ack", repeats=6, bin_file=pb("awswaf"), tls_mod="rnd,rndsni,dupsid", faked_pat=True),
            _make_dna("fake,hostfakesplit", pos="1", fooling="ts", repeats=4, tls_mod="sni_only", fake_host="www.google.com", midhost=True, altorder=1),
            _make_dna("fake,hostfakesplit", pos="1", fooling="ts,md5sig", repeats=6, bin_file=pb("sochi"), tls_mod="rnd,dupsid", fake_host="mail.ru", midhost=True, altorder=0),
            _make_dna("syndata,fake,multisplit", pos="1,midsld", fooling="ts", repeats=6, seqovl=652, bin_file=pb("google"), tls_mod="rnd,dupsid", wssize="1:6"),
            _make_dna("syndata,fake,fakeddisorder", pos="1,midsld", fooling="ts", repeats=6, bin_file=pb("sochi"), tls_mod="rnd,dupsid", faked_pat=True, wssize="1:6"),
            _make_dna("syndata,fake,multidisorder", pos="1,midsld", fooling="badseq", repeats=6, badseq_inc=-10000, bin_file=pb("sferum"), tls_mod="rnd,dupsid,padencap", wssize="1:6"),
            _make_dna("syndata,fake,hostfakesplit", pos="1", fooling="ts", repeats=4, bin_file=pb("max"), tls_mod="rnd,dupsid", fake_host="ya.ru", midhost=True, altorder=1),
            _make_dna("fake,multisplit", pos="1,midsld", fooling="autottl", repeats=6, seqovl=568, bin_file=pb("google"), tls_mod="rnd,dupsid"),
            _make_dna("fake,fakedsplit", pos="1,midsld", fooling="autottl_wide", repeats=6, bin_file=pb("steamstatic"), tls_mod="rnd,dupsid,padencap", faked_pat=True),
            _make_dna("fake,fakeddisorder", pos="1,midsld", fooling="autottl_deep", repeats=6, bin_file=pb("teamspeak"), tls_mod="rnd,rndsni,dupsid", faked_pat=True),
            _make_dna("multisplit", pos="1,midsld", fooling="ts", repeats=2, seqovl=681, bin_file=pb("google"), wssize="1:6"),
            _make_dna("multidisorder", pos="1,midsld,endhost-1", fooling="ts", repeats=2, wssize="1:6")
        ]
        if self.mode == "fast":
            fast_idx = [0, 3, 5, 7, 9, 10, 12, 13, 15, 16]
            return [all_seeds[i] for i in fast_idx if i < len(all_seeds)]
        full_idx = [0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 21, 23]
        return [all_seeds[i] for i in full_idx if i < len(all_seeds)]

    def _dna_to_args(self, dna, is_google=False, include_http=False):
        parts = []
        if dna.get("wssize"):
            parts.append(f'--wssize={dna["wssize"]}')
            parts.append('--wssize-cutoff=n2')
        parts.append(f'--dpi-desync={dna["desync"]}')
        host = "www.google.com" if is_google else dna["fake_host"]
        mode_tokens = dna["desync"].split(",")
        uses_fake = ("fake" in mode_tokens or "syndata" in mode_tokens or "faked" in dna["desync"] or "hostfakesplit" in dna["desync"])

        if "hostfakesplit" in dna["desync"]:
            h_alt = 1 if (dna.get("altorder", 1) % 2) else 0
            parts.append(f'--dpi-desync-hostfakesplit-mod=host={host},altorder={h_alt}')
            if dna.get("midhost"):
                parts.append('--dpi-desync-hostfakesplit-midhost=midsld')
        else:
            parts.append(f'--dpi-desync-split-pos={dna["pos"]}')

        if "fakedsplit" in dna["desync"] or "fakeddisorder" in dna["desync"]:
            if dna.get("faked_pat"):
                parts.append('--dpi-desync-fakedsplit-pattern=0x00')
            f_alt = max(0, min(3, int(dna.get("altorder", 1))))
            if f_alt != 1:
                parts.append(f'--dpi-desync-fakedsplit-mod=altorder={f_alt}')

        if dna["seqovl"] > 0 and ("multisplit" in dna["desync"] or "multidisorder" in dna["desync"]):
            bsize = self._get_bin_size(dna["bin_file"])
            if bsize > 20:
                ovl = min(dna["seqovl"], bsize - 1)
                parts.append(f'--dpi-desync-split-seqovl={ovl}')
                parts.append(f'--dpi-desync-split-seqovl-pattern="%BIN%{dna["bin_file"]}"')

        if uses_fake:
            if dna["fooling"] == "autottl":
                parts.append('--dpi-desync-autottl=2')
            elif dna["fooling"] == "autottl_wide":
                parts.append('--dpi-desync-autottl=1:3-12')
            elif dna["fooling"] == "autottl_deep":
                parts.append('--dpi-desync-autottl=2:3-20')
            elif dna["fooling"] == "ttl":
                parts.append(f'--dpi-desync-ttl={dna["ttl"]}')
            elif dna["fooling"] == "badseq_ack":
                parts.append('--dpi-desync-fooling=badseq')
                parts.append('--dpi-desync-badack-increment=-66000')
            else:
                parts.append(f'--dpi-desync-fooling={dna["fooling"]}')
                if "badseq" in dna["fooling"]:
                    parts.append(f'--dpi-desync-badseq-increment={dna["badseq_inc"]}')
                if "ts" in dna["fooling"] and dna.get("ts_inc", 0) != 0:
                    parts.append(f'--dpi-desync-ts-increment={dna["ts_inc"]}')
            parts.append(f'--dpi-desync-repeats={dna["repeats"]}')

        if "syndata" in mode_tokens:
            if self._get_bin_size(dna["bin_file"]) > 0:
                parts.append(f'--dpi-desync-fake-syndata="%BIN%{dna["bin_file"]}"')
            elif self._available_bins:
                parts.append(f'--dpi-desync-fake-syndata="%BIN%{self._pick_bin("google")}"')

        if "fake" in mode_tokens:
            tmod = dna["tls_mod"]
            if dna["bin_file"] in ("0x00000000", "!") and tmod != "sni_only":
                parts.append(f'--dpi-desync-fake-tls={dna["bin_file"]}')
            elif dna["bin_file"] and tmod != "sni_only" and self._get_bin_size(dna["bin_file"]) > 0:
                parts.append(f'--dpi-desync-fake-tls="%BIN%{dna["bin_file"]}"')

            if tmod == "rnd,dupsid":
                parts.append('--dpi-desync-fake-tls-mod=rnd,dupsid')
            elif tmod == "rnd,dupsid,sni":
                parts.append(f'--dpi-desync-fake-tls-mod=rnd,dupsid,sni={host}')
            elif tmod == "rnd,dupsid,padencap":
                parts.append('--dpi-desync-fake-tls-mod=rnd,dupsid,padencap')
            elif tmod == "rnd,rndsni,dupsid":
                parts.append('--dpi-desync-fake-tls-mod=rnd,rndsni,dupsid')
            elif tmod == "rnd,rndsni,dupsid,padencap":
                parts.append('--dpi-desync-fake-tls-mod=rnd,rndsni,dupsid,padencap')
            elif tmod == "sni_only":
                parts.append(f'--dpi-desync-fake-tls-mod=rnd,dupsid,sni={host}')
            elif not dna["bin_file"]:
                parts.append('--dpi-desync-fake-tls-mod=none')

            if include_http:
                hbin = dna["bin_file"] if self._get_bin_size(dna["bin_file"]) > 0 else self._pick_bin("sferum")
                if hbin:
                    parts.append(f'--dpi-desync-fake-http="%BIN%{hbin}"')

        return " ".join(parts)

    def _cli_signature(self, g_dna, cf_dna, gen_dna):
        return (
            self._dna_to_args(g_dna, is_google=True, include_http=False),
            self._dna_to_args(cf_dna, is_google=False, include_http=True),
            self._dna_to_args(gen_dna, is_google=False, include_http=True)
        )

    def short_dna_label(self, dna):
        if dna is None:
            return "—"
        if dna["fooling"] == "ttl":
            f_str = f'ttl={dna["ttl"]}'
        elif dna["fooling"] == "autottl_wide":
            f_str = "autottl"
        elif dna["fooling"] == "autottl_deep":
            f_str = "autottl+"
        elif dna["fooling"] == "badseq_ack":
            f_str = "badseq(ack)"
        else:
            f_str = dna["fooling"]
        ws = " · ws" if dna.get("wssize") else ""
        return f'{dna["desync"]} · {f_str} · r={dna["repeats"]}{ws}'

    def _build_full_line(self, g_dna, cf_dna, gen_dna):
        g_tcp = self._dna_to_args(g_dna, is_google=True, include_http=False)
        cf_tcp = self._dna_to_args(cf_dna, is_google=False, include_http=True)
        cf_media = self._dna_to_args(cf_dna, is_google=False, include_http=False)
        gen_tcp = self._dna_to_args(gen_dna, is_google=False, include_http=True)
        gen_ip = self._dna_to_args(gen_dna, is_google=False, include_http=False)

        quic_g = '--dpi-desync-fake-quic="%BIN%quic_initial_www_google_com.bin"' if os.path.exists(os.path.join(self.bin_path, "quic_initial_www_google_com.bin")) else ""
        quic_cf = '--dpi-desync-fake-quic="%BIN%quic_initial_lemana_pro.bin"' if os.path.exists(os.path.join(self.bin_path, "quic_initial_lemana_pro.bin")) else quic_g
        stun_bin = "ACTIVE_DISCORD_UDP.bin" if os.path.exists(os.path.join(self.bin_path, "ACTIVE_DISCORD_UDP.bin")) else "stun.bin"
        stun_fake = f'--dpi-desync-fake-discord="%BIN%{stun_bin}" --dpi-desync-fake-stun="%BIN%{stun_bin}" --dpi-desync-fake-unknown-udp="%BIN%{stun_bin}"' if os.path.exists(os.path.join(self.bin_path, stun_bin)) else ""

        return (
            f'--wf-tcp=80,443,2053,2083,2087,2096,8443,%GameFilter% '
            f'--wf-udp=443,19294-19344,50000-65535,%GameFilter% '
            f'--filter-udp=443 --hostlist="%LISTS%list-google.txt" --dpi-desync=fake --dpi-desync-repeats=6 {quic_g} --new '
            f'--filter-udp=443 --hostlist="%LISTS%list-cf.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-repeats=6 {quic_cf} --new '
            f'--filter-udp=443 --hostlist="%LISTS%list-general.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-repeats=4 {quic_g} --new '
            f'--filter-tcp=443 --hostlist="%LISTS%list-google.txt" --ip-id=zero {g_tcp} --new '
            f'--filter-tcp=80,443 --hostlist="%LISTS%list-cf.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" {cf_tcp} --new '
            f'--filter-tcp=80,443 --hostlist="%LISTS%list-general.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" {gen_tcp} --new '
            f'--filter-udp=443 --ipset="%LISTS%ipset-all.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-repeats=4 {quic_g} --new '
            f'--filter-tcp=80,443,%GameFilter% --ipset="%LISTS%ipset-all.txt" --hostlist-exclude="%LISTS%list-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" {gen_ip} --new '
            f'--filter-udp=19294-19344,50000-65535 --filter-l7=discord,stun,unknown --dpi-desync=fake --dpi-desync-any-protocol=1 --dpi-desync-cutoff=d2 --dpi-desync-repeats=3 {stun_fake} --new '
            f'--filter-udp=%GameFilter% --ipset="%LISTS%ipset-all.txt" --ipset-exclude="%LISTS%ipset-exclude.txt" --dpi-desync=fake --dpi-desync-autottl=2 --dpi-desync-repeats=2 --dpi-desync-any-protocol=1 --dpi-desync-cutoff=d2 --new '
            f'--filter-tcp=2053,2083,2087,2096,8443 --hostlist-domains=discord.media {cf_media}'
        )

    def _record_gene_stats(self, branch, dna, reward):
        self._branch_trials[branch] += 1
        b_stats = self._gene_stats[branch]
        for gene in ("desync", "fooling", "bin_file", "tls_mod", "pos", "seqovl", "repeats", "wssize", "midhost", "faked_pat"):
            key = (gene, dna[gene])
            tot, cnt = b_stats.get(key, (0.0, 0))
            b_stats[key] = (tot + reward, cnt + 1)
        pkey = (dna["desync"], dna["fooling"])
        ptot, pcnt = self._pair_stats[branch].get(pkey, (0.0, 0))
        self._pair_stats[branch][pkey] = (ptot + reward, pcnt + 1)

    def _ucb1_pick(self, pool, branch, gene, exclude, explore=0.6):
        opts = [x for x in pool if x != exclude]
        if not opts:
            return exclude
        b_stats = self._gene_stats[branch]
        total_n = max(2, self._branch_trials[branch])
        ln_n = math.log(total_n)
        weights = []
        for x in opts:
            if (gene, x) in b_stats:
                tot, cnt = b_stats[(gene, x)]
                ucb = (tot / cnt) + explore * math.sqrt(ln_n / cnt)
                weights.append(max(0.05, ucb ** 2.2))
            else:
                weights.append((0.8 + explore) ** 2.2)
        return random.choices(opts, weights=weights, k=1)[0]

    def _pick_synergy(self, branch, current_pair, explore=0.75, prefer_heavy=False):
        p_stats = self._pair_stats[branch]
        total_n = max(2, self._branch_trials[branch])
        ln_n = math.log(total_n)
        heavy_modes = {
            "syndata,fake,multisplit", "syndata,fake,multidisorder", "syndata,fake,fakeddisorder",
            "syndata,fake,hostfakesplit", "syndata,multisplit", "syndata,multidisorder",
            "syndata,fakeddisorder", "fake,multidisorder", "fake,fakeddisorder", "fake,multisplit"
        }
        all_pairs = [(d, f) for d in DESYNC_MODES for f in FOOLING_MODES if (d, f) != current_pair]
        weights = []
        for pair in all_pairs:
            boost = 1.5 if (prefer_heavy and pair[0] in heavy_modes) else 1.0
            if pair in p_stats:
                tot, cnt = p_stats[pair]
                ucb = (tot / cnt) + explore * math.sqrt(ln_n / cnt)
                weights.append(max(0.04, (ucb ** 2.5) * boost))
            else:
                d_s = self._gene_stats[branch].get(("desync", pair[0]), (0.5, 1))
                f_s = self._gene_stats[branch].get(("fooling", pair[1]), (0.5, 1))
                prior = 0.5 * (d_s[0] / d_s[1] + f_s[0] / f_s[1]) + explore * 0.7
                weights.append(max(0.05, (prior ** 2.2) * boost))
        return random.choices(all_pairs, weights=weights, k=1)[0]

    def _crossover(self, d1, d2):
        child = d1.copy()
        diffs = [k for k in d1 if d1[k] != d2[k]]
        if not diffs:
            return child, ""
        picked = random.sample(diffs, k=max(1, len(diffs) // 2))
        changes = []
        for k in picked:
            child[k] = d2[k]
            val = str(d2[k]).replace("tls_clienthello_", "").replace(".bin", "") if k == "bin_file" else d2[k]
            changes.append(f"{k}={val if val != '' else 'off'}")
        return child, ", ".join(changes[:3])

    def _mutate(self, dna, branch="yt", steps=1, speed_tune=False, radical=False, low_pass=False, has_timeouts=False):
        d = dna.copy()
        changes = []
        used = set()
        if radical:
            nd, nf = self._pick_synergy(branch, (d["desync"], d["fooling"]), explore=0.85, prefer_heavy=has_timeouts)
            changes.append(f"{nd} + {nf}")
            d["desync"] = nd
            d["fooling"] = nf
            used.update(("desync", "fooling"))
            if "badseq" in nf:
                d["badseq_inc"] = random.choice(BADSEQ_INC_LIST)
            if nf == "ttl":
                d["ttl"] = random.choice(TTL_LIST)
            if has_timeouts and random.random() < 0.45:
                d["wssize"] = "1:6" if d["wssize"] == "" else ""
                used.add("wssize")
            steps = max(0, steps - 1)

        for _ in range(steps):
            mode_tokens = d["desync"].split(",")
            if speed_tune:
                mutable = ["repeats", "pos", "wssize"]
                if ("multisplit" in d["desync"] or "multidisorder" in d["desync"]) and self._get_bin_size(d["bin_file"]) > 20:
                    mutable.append("seqovl")
                if "fake" in mode_tokens or "syndata" in mode_tokens:
                    mutable.extend(["tls_mod", "bin_file"])
            else:
                mutable = ["desync", "fooling", "wssize"]
                if not low_pass:
                    mutable.append("repeats")
                if "hostfakesplit" not in d["desync"]:
                    mutable.append("pos")
                else:
                    mutable.extend(["fake_host", "midhost", "altorder"])
                if "faked" in d["desync"]:
                    mutable.extend(["faked_pat", "altorder"])
                if "badseq" in d["fooling"] and d["fooling"] != "badseq_ack":
                    mutable.append("badseq_inc")
                if "ts" in d["fooling"]:
                    mutable.append("ts_inc")
                if d["fooling"] == "ttl":
                    mutable.append("ttl")
                if "fake" in mode_tokens or "syndata" in mode_tokens:
                    mutable.extend(["tls_mod", "bin_file"])
                    if d["tls_mod"] in ("sni_only", "rnd,dupsid,sni") and "fake_host" not in mutable:
                        mutable.append("fake_host")
                if (not low_pass) and ("multisplit" in d["desync"] or "multidisorder" in d["desync"]) and self._get_bin_size(d["bin_file"]) > 20:
                    mutable.append("seqovl")

            avail = [g for g in mutable if g not in used]
            if not avail:
                break
            gene = "wssize" if (has_timeouts and low_pass and "wssize" in avail and d["wssize"] == "" and random.random() < 0.4) else random.choice(avail)
            used.add(gene)
            old_val = d[gene]
            if gene == "desync":
                d["desync"] = self._ucb1_pick(DESYNC_MODES, branch, gene, old_val)
            elif gene == "pos":
                d["pos"] = self._ucb1_pick(SPLIT_POSITIONS, branch, gene, old_val)
            elif gene == "fooling":
                d["fooling"] = self._ucb1_pick(FOOLING_MODES, branch, gene, old_val)
            elif gene == "repeats":
                d["repeats"] = self._ucb1_pick(REPEATS_LIST, branch, gene, old_val, explore=0.35)
            elif gene == "seqovl":
                d["seqovl"] = self._ucb1_pick(SEQOVL_LIST, branch, gene, old_val, explore=0.45)
            elif gene == "badseq_inc":
                d["badseq_inc"] = random.choice([x for x in BADSEQ_INC_LIST if x != old_val])
            elif gene == "ts_inc":
                d["ts_inc"] = random.choice([x for x in [0, -600000, -100000] if x != old_val])
            elif gene == "ttl":
                d["ttl"] = random.choice([x for x in TTL_LIST if x != old_val])
            elif gene == "tls_mod":
                d["tls_mod"] = self._ucb1_pick(TLS_MOD_LIST, branch, gene, old_val)
            elif gene == "bin_file":
                d["bin_file"] = self._ucb1_pick(["", "0x00000000", "!"] + self._available_bins, branch, gene, old_val)
            elif gene == "fake_host":
                d["fake_host"] = random.choice([x for x in FAKE_HOSTS if x != old_val])
            elif gene == "wssize":
                d["wssize"] = "1:6" if old_val == "" else ""
            elif gene == "midhost":
                d["midhost"] = not old_val
            elif gene == "altorder":
                pool = [0, 1] if "hostfakesplit" in d["desync"] else ALTORDER_LIST
                opts = [x for x in pool if x != old_val]
                d["altorder"] = random.choice(opts) if opts else pool[0]
            elif gene == "faked_pat":
                d["faked_pat"] = not old_val
            nv = d[gene] if d[gene] != "" else "off"
            if gene == "bin_file":
                nv = str(nv).replace("tls_clienthello_", "").replace(".bin", "")
            changes.append(f"{gene}={nv}")
        return d, " · ".join(changes)

    def _kill_active_proc(self):
        with self._proc_lock:
            p = self._active_proc
            self._active_proc = None
        if p is not None:
            killed = False
            try:
                p.kill()
                p.wait(timeout=0.5)
                killed = True
            except Exception:
                pass
            try:
                if p.stderr:
                    p.stderr.close()
            except Exception:
                pass
            return killed
        return False

    def _stop_winws(self, full=False):
        killed = self._kill_active_proc()
        if full and self._stop_winws_fn:
            try:
                self._stop_winws_fn()
                return
            except Exception:
                pass
        if (not full) and killed:
            time.sleep(0.05)
            return
        subprocess.run(["taskkill", "/F", "/IM", "winws.exe"], capture_output=True, creationflags=0x08000000)
        time.sleep(0.08 if not full else 0.16)

    def _start_winws(self, cmd_template):
        raw_args = cmd_template.replace("%BIN%", self.bin_path + os.sep).replace("%LISTS%", self.lists_path + os.sep).replace("%GameFilter%", "12")
        proc = subprocess.Popen(
            f'"{self.winws_exe}" {raw_args}',
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=0x08000000,
            cwd=self.bin_path
        )
        with self._proc_lock:
            self._active_proc = proc
        time.sleep(0.26)
        if proc.poll() is not None:
            err_raw = proc.stderr.read().decode("utf-8", errors="ignore").strip() if proc.stderr else ""
            err_line = err_raw.splitlines()[0][:80] if err_raw else f"Exit {proc.returncode}"
            self._kill_active_proc()
            return None, err_line
        return proc, ""

    def _check_target(self, group, name, url, target_bytes, fast=True):
        tid = threading.get_ident()
        _DNS_ACTIVE_SCOPES[tid] = self._dns_cache
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0", "Connection": "close"}
        timeout_pair = (1.7, 2.2) if fast else (2.4, 3.0)
        try:
            for attempt in range(2):
                if self.is_stopped():
                    return group, name, False, 0, 0, "Stop"
                t0 = time.perf_counter()
                downloaded = 0
                try:
                    with requests.Session() as s:
                        r = s.get(url, headers=headers, timeout=timeout_pair, verify=False, allow_redirects=(target_bytes > 0), stream=True)
                        limit = target_bytes if target_bytes > 0 else 4096
                        for chunk in r.iter_content(chunk_size=16384):
                            if not chunk or self.is_stopped():
                                break
                            downloaded += len(chunk)
                            if downloaded >= limit:
                                break
                        r.close()
                        elapsed = max(time.perf_counter() - t0, 0.001)
                        ms = int(elapsed * 1000)
                        kbps = int((downloaded / 1024) / elapsed) if target_bytes > 0 else 0
                        return group, name, True, ms, kbps, "OK"
                except requests.exceptions.ConnectTimeout:
                    return group, name, False, 0, 0, "Timeout"
                except requests.exceptions.ReadTimeout:
                    return group, name, False, 0, 0, "ТСПУ"
                except requests.exceptions.SSLError:
                    return group, name, False, 0, 0, "TLS"
                except requests.exceptions.ConnectionError as e:
                    se = str(e).lower()
                    if "getaddrinfo" in se or "failed to resolve" in se:
                        if attempt == 0:
                            time.sleep(0.1)
                            continue
                        return group, name, False, 0, 0, "DNS"
                    if any(k in se for k in ("10054", "reset", "aborted", "remotedisconnected")):
                        return group, name, False, 0, 0, "RST"
                    return group, name, False, 0, 0, "Err"
                except Exception:
                    return group, name, False, 0, 0, "Err"
            return group, name, False, 0, 0, "Err"
        finally:
            _DNS_ACTIVE_SCOPES.pop(tid, None)

    def _probe_subset(self, g_dna, cf_dna, gen_dna, subset_tasks):
        if self.is_stopped():
            return 0, len(subset_tasks)
        self._stop_winws(full=False)
        cmd_template = self._build_full_line(g_dna, cf_dna, gen_dna)
        proc, _ = self._start_winws(cmd_template)
        if proc is None:
            return 0, len(subset_tasks)
        ok_cnt = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, max(1, len(subset_tasks)))) as ex:
            futs = [ex.submit(self._check_target, g, n, u, b, True) for g, n, u, b in subset_tasks]
            for f in concurrent.futures.as_completed(futs):
                _, _, ok, _, _, _ = f.result()
                if ok:
                    ok_cnt += 1
        self._stop_winws(full=False)
        return ok_cnt, len(subset_tasks)

    def _evaluate(self, g_dna, cf_dna, gen_dna, runs=1, use_winws=True, branch_only=None, fallback_res=None, fast=True):
        self._stop_winws(full=False)
        cmd_template = self._build_full_line(g_dna, cf_dna, gen_dna) if use_winws else ""
        if use_winws:
            proc, err_line = self._start_winws(cmd_template)
            if proc is None:
                return {
                    "g_dna": g_dna, "cf_dna": cf_dna, "gen_dna": gen_dna, "cmd": cmd_template,
                    "yt_ok": 0, "yt_total": len(self.yt_targets), "yt_ping": 9999, "yt_kbps": 0, "yt_fails": [f"winws ({err_line})"], "yt_flaky": [], "min_yt_ok": 0,
                    "cf_ok": 0, "cf_total": len(self.cf_targets), "cf_ping": 9999, "cf_fails": [], "cf_flaky": [], "min_cf_ok": 0,
                    "gen_ok": 0, "gen_total": len(self.gen_targets), "gen_ping": 9999, "gen_fails": [], "gen_flaky": [], "min_gen_ok": 0,
                    "total_fails_all_runs": 99
                }

        if branch_only == "yt":
            tasks = [("yt", n, u, b) for n, u, b in self.yt_targets]
        elif branch_only == "cf":
            tasks = [("cf", n, u, b) for n, u, b in self.cf_targets]
        elif branch_only == "gen":
            tasks = [("gen", n, u, b) for n, u, b in self.gen_targets]
        else:
            tasks = (
                [("yt", n, u, b) for n, u, b in self.yt_targets]
                + [("cf", n, u, b) for n, u, b in self.cf_targets]
                + [("gen", n, u, b) for n, u, b in self.gen_targets]
            )

        run_results = []
        max_w = min(48, max(1, len(tasks)))
        for r_i in range(runs):
            if self.is_stopped():
                break
            yt_ok, yt_ms, yt_kbps_list, yt_fails = 0, 0, [], []
            cf_ok, cf_ms, cf_fails = 0, 0, []
            gen_ok, gen_ms, gen_fails = 0, 0, []
            ok_names = {b: set() for b in BRANCHES}
            fail_map = {b: {} for b in BRANCHES}
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as ex:
                futs = [ex.submit(self._check_target, g, n, u, b, fast) for g, n, u, b in tasks]
                for f in concurrent.futures.as_completed(futs):
                    grp, name, ok, ms, kbps, msg = f.result()
                    if ok:
                        ok_names[grp].add(name)
                    else:
                        fail_map[grp][name] = msg
                    if grp == "yt":
                        if ok:
                            yt_ok += 1
                            yt_ms += ms
                            if kbps > 0:
                                yt_kbps_list.append(kbps)
                        else:
                            yt_fails.append(f"{name}[{msg}]")
                    elif grp == "cf":
                        if ok:
                            cf_ok += 1
                            cf_ms += ms
                        else:
                            cf_fails.append(f"{name}[{msg}]")
                    else:
                        if ok:
                            gen_ok += 1
                            gen_ms += ms
                        else:
                            gen_fails.append(f"{name}[{msg}]")
            if self.is_stopped():
                break
            run_results.append({
                "yt_ok": yt_ok, "yt_ping": int(yt_ms / yt_ok) if yt_ok else 9999,
                "yt_kbps": int(sum(yt_kbps_list) / len(yt_kbps_list)) if yt_kbps_list else 0, "yt_fails": yt_fails,
                "cf_ok": cf_ok, "cf_ping": int(cf_ms / cf_ok) if cf_ok else 9999, "cf_fails": cf_fails,
                "gen_ok": gen_ok, "gen_ping": int(gen_ms / gen_ok) if gen_ok else 9999, "gen_fails": gen_fails,
                "ok_names": ok_names, "fail_map": fail_map
            })
            if r_i + 1 < runs and not self.is_stopped():
                time.sleep(0.14)

        self._stop_winws(full=False)
        if not run_results:
            run_results = [{
                "yt_ok": 0, "yt_ping": 9999, "yt_kbps": 0, "yt_fails": [],
                "cf_ok": 0, "cf_ping": 9999, "cf_fails": [],
                "gen_ok": 0, "gen_ping": 9999, "gen_fails": [],
                "ok_names": {b: set() for b in BRANCHES},
                "fail_map": {b: {} for b in BRANCHES}
            }]
        actual_runs = len(run_results)

        def _agg(prefix):
            branch_names = [n for g, n, _, _ in tasks if g == prefix]
            min_ok = min(x[f"{prefix}_ok"] for x in run_results)
            pings = [x[f"{prefix}_ping"] for x in run_results if x[f"{prefix}_ok"] > 0]
            avg_ping = int(sum(pings) / len(pings)) if pings else 9999
            hard_fails = []
            flaky_fails = []
            ok_sites = 0
            for name in branch_names:
                ok_n = sum(1 for x in run_results if name in x["ok_names"][prefix])
                fail_msgs = [x["fail_map"][prefix][name] for x in run_results if name in x["fail_map"][prefix]]
                fail_n = len(fail_msgs)
                err = fail_msgs[-1] if fail_msgs else "Err"
                if ok_n > fail_n:
                    ok_sites += 1
                    if fail_n > 0:
                        flaky_fails.append(f"{name} ({fail_n}/{actual_runs} {err})")
                else:
                    if actual_runs > 1 and ok_n > 0:
                        hard_fails.append(f"{name}[{err} {fail_n}/{actual_runs}]")
                    else:
                        hard_fails.append(f"{name}[{err}]")
            fc = sum(len(x[f"{prefix}_fails"]) for x in run_results)
            return ok_sites, min_ok, avg_ping, hard_fails, flaky_fails, fc

        if branch_only is not None and fallback_res is not None:
            out = {
                "g_dna": g_dna, "cf_dna": cf_dna, "gen_dna": gen_dna, "cmd": cmd_template,
                "yt_ok": fallback_res["yt_ok"], "yt_total": len(self.yt_targets), "yt_ping": fallback_res["yt_ping"],
                "yt_kbps": fallback_res["yt_kbps"], "yt_fails": list(fallback_res["yt_fails"]), "yt_flaky": list(fallback_res.get("yt_flaky", [])), "min_yt_ok": fallback_res["min_yt_ok"],
                "cf_ok": fallback_res["cf_ok"], "cf_total": len(self.cf_targets), "cf_ping": fallback_res["cf_ping"],
                "cf_fails": list(fallback_res["cf_fails"]), "cf_flaky": list(fallback_res.get("cf_flaky", [])), "min_cf_ok": fallback_res["min_cf_ok"],
                "gen_ok": fallback_res["gen_ok"], "gen_total": len(self.gen_targets), "gen_ping": fallback_res["gen_ping"],
                "gen_fails": list(fallback_res["gen_fails"]), "gen_flaky": list(fallback_res.get("gen_flaky", [])), "min_gen_ok": fallback_res["min_gen_ok"]
            }
            ok_sites, min_ok, avg_ping, hard_fails, flaky_fails, fc = _agg(branch_only)
            out[f"{branch_only}_ok"] = ok_sites
            out[f"min_{branch_only}_ok"] = min_ok
            out[f"{branch_only}_ping"] = avg_ping
            out[f"{branch_only}_fails"] = hard_fails
            out[f"{branch_only}_flaky"] = flaky_fails
            if branch_only == "yt":
                out["yt_kbps"] = int(sum(x["yt_kbps"] for x in run_results) / actual_runs)
            other_fails = sum(len(out[f"{b}_fails"]) for b in BRANCHES if b != branch_only)
            out["total_fails_all_runs"] = fc + other_fails
            return out

        yt_ok, min_yt, yt_ping, yt_fails, yt_flaky, yt_fc = _agg("yt")
        cf_ok, min_cf, cf_ping, cf_fails, cf_flaky, cf_fc = _agg("cf")
        gen_ok, min_gen, gen_ping, gen_fails, gen_flaky, gen_fc = _agg("gen")
        return {
            "g_dna": g_dna, "cf_dna": cf_dna, "gen_dna": gen_dna, "cmd": cmd_template,
            "yt_ok": yt_ok, "yt_total": len(self.yt_targets), "yt_ping": yt_ping,
            "yt_kbps": int(sum(x["yt_kbps"] for x in run_results) / actual_runs), "yt_fails": yt_fails, "yt_flaky": yt_flaky, "min_yt_ok": min_yt,
            "cf_ok": cf_ok, "cf_total": len(self.cf_targets), "cf_ping": cf_ping, "cf_fails": cf_fails, "cf_flaky": cf_flaky, "min_cf_ok": min_cf,
            "gen_ok": gen_ok, "gen_total": len(self.gen_targets), "gen_ping": gen_ping, "gen_fails": gen_fails, "gen_flaky": gen_flaky, "min_gen_ok": min_gen,
            "total_fails_all_runs": yt_fc + cf_fc + gen_fc
        }

    def _branch_reward(self, r, b):
        ratio = r[f"{b}_ok"] / max(1, r[f"{b}_total"])
        ping = r[f"{b}_ping"]
        ping_bonus = max(0.0, (1.0 - min(ping, 2000) / 2000.0) * 0.08) if ratio > 0 else 0.0
        spd_bonus = min(0.15, (r["yt_kbps"] / 1500.0) * 0.15) if (b == "yt" and ratio == 1.0) else 0.0
        return min(1.2, ratio + spd_bonus + ping_bonus)

    def _branch_score(self, r, b):
        if b == "yt":
            return (r["min_yt_ok"] == r["yt_total"], r["min_yt_ok"], r["yt_ok"], r["yt_kbps"] >= 350, r["yt_kbps"] // 25, -r["yt_ping"])
        return (r[f"min_{b}_ok"] == r[f"{b}_total"], r[f"min_{b}_ok"], r[f"{b}_ok"], -r[f"{b}_ping"])

    def _total_score(self, r):
        all_ok = (r["yt_ok"] == r["yt_total"] and r["cf_ok"] == r["cf_total"] and r["gen_ok"] == r["gen_total"])
        return (
            r["total_fails_all_runs"] == 0,
            all_ok,
            r["min_yt_ok"] == r["yt_total"],
            r["min_cf_ok"] == r["cf_total"],
            -r["total_fails_all_runs"],
            r["min_yt_ok"] + r["min_cf_ok"] + r["min_gen_ok"],
            r["yt_ok"] + r["cf_ok"] + r["gen_ok"],
            r["yt_kbps"] >= 350,
            r["yt_kbps"] // 25,
            -(r["yt_ping"] + r["cf_ping"] + r["gen_ping"])
        )

    def _calc_tspu(self, base_res, seed_results, winner):
        tot = max(1, base_res["yt_total"] + base_res["cf_total"] + base_res["gen_total"])
        base_ok = base_res["yt_ok"] + base_res["cf_ok"] + base_res["gen_ok"]
        blocked_ratio = (tot - base_ok) / tot
        if seed_results:
            avg_seed_ok = sum(r["yt_ok"] + r["cf_ok"] + r["gen_ok"] for r in seed_results) / len(seed_results)
            seed_fail_ratio = (tot - avg_seed_ok) / tot
            perfect_seeds = sum(1 for r in seed_results if r["total_fails_all_runs"] == 0)
            hard_ratio = 1.0 - (perfect_seeds / len(seed_results))
            yt_tot = max(1, base_res["yt_total"])
            yt_fail_ratio = 1.0 - (sum(r["yt_ok"] / yt_tot for r in seed_results) / len(seed_results))
        else:
            seed_fail_ratio, hard_ratio, yt_fail_ratio = blocked_ratio, 0.0, 0.0
        win_penalty = min(15.0, winner["total_fails_all_runs"] * 3.0)
        score = blocked_ratio * 25.0 + seed_fail_ratio * 25.0 + hard_ratio * 35.0 + yt_fail_ratio * 15.0 + win_penalty
        pct = int(round(min(100.0, max(0.0, score))))
        verdict = "жесткий" if pct >= 80 else ("сильный" if pct >= 60 else ("средний" if pct >= 35 else "мягкий"))
        return pct, verdict

    def _get_failing_tasks(self, branch, res):
        targets = self.yt_targets if branch == "yt" else (self.cf_targets if branch == "cf" else self.gen_targets)
        fail_names = {f.split("[")[0] for f in res[f"{branch}_fails"]}
        return [(branch, n, u, b) for n, u, b in targets if n in fail_names]

    def run(self):
        t0 = time.time()
        if not os.path.exists(self.winws_exe):
            self._emit({"type": "error", "message": "Не найден bin/winws.exe"})
            return

        best_overall = None
        base_res = None
        seed_results = []
        hard_provider = False

        try:
            self._emit({"type": "status", "text": "Подготовка DNS и доменов..."})
            self._stop_winws(full=True)
            if self._manage_hosts_fn:
                self._manage_hosts_fn(True)
            self._load_targets()
            dns_ok, dns_tot = self._warmup_dns()
            if self.is_stopped():
                self._emit({"type": "done", "cancelled": True, "winner": None, "base": None, "elapsed": int(time.time() - t0)})
                return

            seeds = self._build_seeds()
            max_mutations = 10 if self.mode == "fast" else 24
            stress_runs = 2 if self.mode == "fast" else 3
            top_k = 2 if self.mode == "fast" else 3
            mut_time_cap = 55.0 if self.mode == "fast" else 135.0
            total_steps = len(seeds) + 2 + max_mutations + top_k

            self._emit({
                "type": "init", "total_steps": total_steps,
                "yt_total": len(self.yt_targets), "cf_total": len(self.cf_targets),
                "gen_total": len(self.gen_targets), "dns_ok": dns_ok, "dns_tot": dns_tot
            })

            self._emit({"type": "status", "text": "Замер сети без обхода..."})
            base_res = self._evaluate(None, None, None, runs=1, use_winws=False, fast=True)
            if self.is_stopped():
                self._emit({"type": "done", "cancelled": True, "winner": None, "base": None, "steps_done": 0, "elapsed": int(time.time() - t0)})
                return
            self._emit({"type": "base", "res": base_res})

            best_by_branch = {b: None for b in BRANCHES}
            dna_keys = {"yt": "g_dna", "cf": "cf_dna", "gen": "gen_dna"}
            tested_cli = set()
            candidates = []
            step = 0

            for idx_s, seed in enumerate(seeds, 1):
                if self.is_stopped():
                    break
                sig = self._cli_signature(seed, seed, seed)
                if sig in tested_cli:
                    continue
                tested_cli.add(sig)
                step += 1
                self._emit({"type": "status", "text": f"Базовые методы ({idx_s}/{len(seeds)})..."})
                res = self._evaluate(seed, seed, seed, runs=1, fast=True)
                if self.is_stopped():
                    break
                for b in BRANCHES:
                    self._record_gene_stats(b, res[dna_keys[b]], self._branch_reward(res, b))
                    if best_by_branch[b] is None or self._branch_score(res, b) > self._branch_score(best_by_branch[b], b):
                        best_by_branch[b] = res
                candidates.append(res)
                is_rec = best_overall is None or self._total_score(res) > self._total_score(best_overall)
                if is_rec:
                    best_overall = res
                self._emit({
                    "type": "step", "step": step, "total": total_steps, "stage": "БАЗА",
                    "res": res, "best": best_overall, "is_record": is_rec,
                    "delta": self.short_dna_label(seed)
                })

            seed_results = list(candidates)

            if (not self.is_stopped()) and all(best_by_branch[b] is not None for b in BRANCHES):
                h_g = best_by_branch["yt"]["g_dna"]
                h_cf = best_by_branch["cf"]["cf_dna"]
                h_gen = best_by_branch["gen"]["gen_dna"]
                sig = self._cli_signature(h_g, h_cf, h_gen)
                if sig not in tested_cli:
                    tested_cli.add(sig)
                    step += 1
                    self._emit({"type": "status", "text": "Сборка 3-канального гибрида..."})
                    res = self._evaluate(h_g, h_cf, h_gen, runs=1, fast=True)
                    if not self.is_stopped():
                        for b in BRANCHES:
                            self._record_gene_stats(b, res[dna_keys[b]], self._branch_reward(res, b))
                            if self._branch_score(res, b) > self._branch_score(best_by_branch[b], b):
                                best_by_branch[b] = res
                        candidates.append(res)
                        is_rec = self._total_score(res) > self._total_score(best_overall)
                        if is_rec:
                            best_overall = res
                        self._emit({
                            "type": "step", "step": step, "total": total_steps, "stage": "ГИБРИД",
                            "res": res, "best": best_overall, "is_record": is_rec,
                            "delta": "Склейка лучших веток YT + CF + Сайты"
                        })

            stagnation = 0
            perfect_no_gain = 0
            blitz_done = set()
            stag_limit = 5 if self.mode == "fast" else 7
            min_mut = 5 if self.mode == "fast" else 10

            for m_idx in range(max_mutations):
                if self.is_stopped() or best_overall is None:
                    break
                if (time.time() - t0) >= mut_time_cap:
                    break
                g_base = best_overall["g_dna"]
                cf_base = best_overall["cf_dna"]
                gen_base = best_overall["gen_dna"]
                all_perfect = all(best_overall[f"{b}_ok"] == best_overall[f"{b}_total"] for b in BRANCHES)

                if all_perfect and best_overall["yt_kbps"] >= 450 and perfect_no_gain >= 3:
                    break
                if (not all_perfect) and m_idx >= min_mut and stagnation >= stag_limit:
                    hard_provider = True
                    break

                if all_perfect:
                    target_branch = "yt" if m_idx % 3 != 2 else ("cf" if m_idx % 6 == 2 else "gen")
                else:
                    incomplete = [b for b in BRANCHES if best_overall[f"{b}_ok"] < best_overall[f"{b}_total"]]
                    incomplete.sort(key=lambda b: (best_overall[f"{b}_ok"] / max(1, best_overall[f"{b}_total"]), 0 if b == "yt" else (1 if b == "cf" else 2)))
                    target_branch = incomplete[0]

                dna_key = dna_keys[target_branch]
                ok_key = f"{target_branch}_ok"
                tot_key = f"{target_branch}_total"
                b_label = "YT" if target_branch == "yt" else ("CF" if target_branch == "cf" else "GEN")

                if (not all_perfect) and stagnation >= 2 and target_branch not in blitz_done:
                    failing_tasks = self._get_failing_tasks(target_branch, best_overall)
                    if 1 <= len(failing_tasks) <= 5:
                        blitz_done.add(target_branch)
                        blitz_pool = []
                        for mode_s in ("syndata,fake,multisplit", "syndata,fake,fakeddisorder", "syndata,fake,multidisorder", "fake,fakeddisorder", "fake,multisplit", "fake,hostfakesplit"):
                            for fool_s in ("badseq", "ts", "badseq_ack", "ts,md5sig", "datanoack", "autottl_wide"):
                                for ws in ("", "1:6"):
                                    blitz_pool.append(_make_dna(
                                        mode_s, pos="1,midsld" if "hostfakesplit" not in mode_s else "1",
                                        fooling=fool_s, repeats=6, seqovl=652 if "multi" in mode_s else 0,
                                        badseq_inc=random.choice((-10000, -2, 10000)),
                                        bin_file=self._pick_bin(random.choice(("google", "sochi", "max", "sferum", "awswaf"))),
                                        tls_mod=random.choice(("rnd,dupsid", "rnd,dupsid,padencap", "rnd,rndsni,dupsid")),
                                        fake_host="www.google.com" if target_branch == "yt" else random.choice(("ya.ru", "max.ru")),
                                        wssize=ws, midhost=("hostfakesplit" in mode_s), altorder=1, faked_pat=("faked" in mode_s)
                                    ))
                        random.shuffle(blitz_pool)
                        lim_b = 6 if self.mode == "fast" else 8
                        blitz_slice = blitz_pool[:lim_b]
                        best_blitz_ok = 0
                        for idx_b, cand_dna in enumerate(blitz_slice, 1):
                            if self.is_stopped() or (time.time() - t0) >= mut_time_cap:
                                break
                            tg = cand_dna if target_branch == "yt" else g_base
                            tcf = cand_dna if target_branch == "cf" else cf_base
                            tgen = cand_dna if target_branch == "gen" else gen_base
                            sig = self._cli_signature(tg, tcf, tgen)
                            if sig in tested_cli:
                                continue
                            self._emit({"type": "status", "text": f"Добивание {b_label} ({idx_b}/{len(blitz_slice)})..."})
                            b_ok, b_tot = self._probe_subset(tg, tcf, tgen, failing_tasks)
                            if b_ok > best_blitz_ok and b_ok >= max(1, b_tot - 1):
                                best_blitz_ok = b_ok
                                tested_cli.add(sig)
                                step += 1
                                total_steps = max(total_steps, step + top_k)
                                prev_best = best_overall
                                res = self._evaluate(tg, tcf, tgen, runs=1, branch_only=target_branch, fallback_res=best_overall, fast=True)
                                if self.is_stopped():
                                    break
                                self._record_gene_stats(target_branch, res[dna_key], self._branch_reward(res, target_branch))
                                candidates.append(res)
                                is_rec = self._total_score(res) > self._total_score(best_overall)
                                if is_rec:
                                    best_overall = res
                                    if res[ok_key] > prev_best[ok_key]:
                                        stagnation = 0
                                        perfect_no_gain = 0
                                if self._branch_score(res, target_branch) > self._branch_score(best_by_branch[target_branch], target_branch):
                                    best_by_branch[target_branch] = res
                                self._emit({
                                    "type": "step", "step": step, "total": total_steps, "stage": f"БЛИЦ {b_label}",
                                    "res": res, "best": best_overall, "is_record": is_rec,
                                    "delta": self.short_dna_label(cand_dna)
                                })
                                if best_overall[ok_key] == best_overall[tot_key]:
                                    break
                        continue

                elite_pool = []
                seen_b = set()
                sorted_c = sorted(candidates, key=lambda r: self._branch_score(r, target_branch), reverse=True)
                best_b_ok = sorted_c[0][ok_key] if sorted_c else 0
                for c in sorted_c:
                    if c[ok_key] < max(1, best_b_ok - 1):
                        continue
                    bsig = self._dna_to_args(c[dna_key], target_branch == "yt", target_branch != "yt")
                    if bsig not in seen_b:
                        seen_b.add(bsig)
                        elite_pool.append(c[dna_key])
                    if len(elite_pool) == 4:
                        break
                if not elite_pool and sorted_c:
                    elite_pool.append(sorted_c[0][dna_key])

                found_new = False
                delta_txt = ""
                g_cand, cf_cand, gen_cand = g_base, cf_base, gen_base
                branch_fails = best_overall[f"{target_branch}_fails"]
                has_timeouts = any("ТСПУ" in f or "Timeout" in f for f in branch_fails)
                low_pass = (best_overall[ok_key] / max(1, best_overall[tot_key])) < 0.85
                need_radical = (not all_perfect) and (stagnation >= 2)

                for attempt in range(40):
                    use_cross = (len(elite_pool) >= 2) and (not need_radical) and (m_idx % 4 == 3)
                    if use_cross:
                        p1 = elite_pool[0]
                        p2 = random.choice(elite_pool[1:])
                        cand_dna, delta_txt = self._crossover(p1, p2)
                        if not delta_txt:
                            cand_dna, delta_txt = self._mutate(p1, target_branch, steps=1, speed_tune=all_perfect, low_pass=low_pass, has_timeouts=has_timeouts)
                    else:
                        parent = elite_pool[0] if (len(elite_pool) == 1 or random.random() < 0.7) else random.choice(elite_pool[1:])
                        m_steps = 2 if (need_radical and attempt < 20) else 1
                        cand_dna, delta_txt = self._mutate(
                            parent, target_branch, steps=m_steps, speed_tune=all_perfect,
                            radical=(need_radical and attempt < 14), low_pass=low_pass, has_timeouts=has_timeouts
                        )
                    g_cand = cand_dna if target_branch == "yt" else g_base
                    cf_cand = cand_dna if target_branch == "cf" else cf_base
                    gen_cand = cand_dna if target_branch == "gen" else gen_base
                    sig = self._cli_signature(g_cand, cf_cand, gen_cand)
                    if sig not in tested_cli:
                        tested_cli.add(sig)
                        found_new = True
                        break
                if not found_new:
                    continue

                step += 1
                total_steps = max(total_steps, step + top_k)
                self._emit({"type": "status", "text": f"Подбор {b_label}: {delta_txt[:42]}"})
                prev_best = best_overall
                res = self._evaluate(g_cand, cf_cand, gen_cand, runs=1, branch_only=target_branch, fallback_res=best_overall, fast=True)
                if self.is_stopped():
                    break
                self._record_gene_stats(target_branch, res[dna_key], self._branch_reward(res, target_branch))
                candidates.append(res)
                is_rec = self._total_score(res) > self._total_score(best_overall)
                if is_rec:
                    best_overall = res
                    if all_perfect:
                        gained = (res["yt_kbps"] - prev_best["yt_kbps"]) >= 35
                    else:
                        prev_ok = prev_best["yt_ok"] + prev_best["cf_ok"] + prev_best["gen_ok"]
                        cur_ok = res["yt_ok"] + res["cf_ok"] + res["gen_ok"]
                        gained = (cur_ok > prev_ok) or (res["total_fails_all_runs"] < prev_best["total_fails_all_runs"])
                    if gained:
                        stagnation = 0
                        perfect_no_gain = 0
                    else:
                        stagnation += 1
                        if all_perfect:
                            perfect_no_gain += 1
                else:
                    stagnation += 1
                    if all_perfect:
                        perfect_no_gain += 1
                if self._branch_score(res, target_branch) > self._branch_score(best_by_branch[target_branch], target_branch):
                    best_by_branch[target_branch] = res
                self._emit({
                    "type": "step", "step": step, "total": total_steps, "stage": f"ПОДБОР {b_label}",
                    "res": res, "best": best_overall, "is_record": is_rec, "delta": delta_txt
                })

            if (not self.is_stopped()) and all(best_by_branch[b] is not None for b in BRANCHES):
                h_g = best_by_branch["yt"]["g_dna"]
                h_cf = best_by_branch["cf"]["cf_dna"]
                h_gen = best_by_branch["gen"]["gen_dna"]
                sig = self._cli_signature(h_g, h_cf, h_gen)
                if sig not in tested_cli:
                    tested_cli.add(sig)
                    step += 1
                    total_steps = max(total_steps, step + top_k)
                    self._emit({"type": "status", "text": "Финальная склейка веток..."})
                    res = self._evaluate(h_g, h_cf, h_gen, runs=1, fast=True)
                    if not self.is_stopped():
                        candidates.append(res)
                        is_rec = self._total_score(res) > self._total_score(best_overall)
                        if is_rec:
                            best_overall = res
                        self._emit({
                            "type": "step", "step": step, "total": total_steps, "stage": "ГИБРИД",
                            "res": res, "best": best_overall, "is_record": is_rec, "delta": "Финальный гибрид"
                        })

            final_winner = best_overall
            if (not self.is_stopped()) and candidates:
                candidates.sort(key=self._total_score, reverse=True)
                top_list = []
                seen_top = set()
                for c in candidates:
                    sig = self._cli_signature(c["g_dna"], c["cf_dna"], c["gen_dna"])
                    if sig not in seen_top:
                        seen_top.add(sig)
                        top_list.append(c)
                    if len(top_list) == top_k:
                        break
                total_steps = step + len(top_list)
                verified_best = None
                for i_t, cand in enumerate(top_list, 1):
                    if self.is_stopped():
                        break
                    step += 1
                    self._emit({"type": "status", "text": f"Стресс-тест {i_t}/{len(top_list)} (x{stress_runs})..."})
                    ver = self._evaluate(cand["g_dna"], cand["cf_dna"], cand["gen_dna"], runs=stress_runs, fast=False)
                    if self.is_stopped():
                        break
                    is_w = verified_best is None or self._total_score(ver) > self._total_score(verified_best)
                    if is_w:
                        verified_best = ver
                    self._emit({
                        "type": "step", "step": step, "total": total_steps, "stage": f"ТЕСТ x{stress_runs}",
                        "res": ver, "best": verified_best, "is_record": is_w,
                        "delta": f"Сбоев за {stress_runs} прогона: {ver['total_fails_all_runs']}"
                    })
                if verified_best is not None:
                    final_winner = verified_best

            tspu_pct, tspu_verdict = self._calc_tspu(base_res, seed_results, final_winner) if (base_res and final_winner) else (0, "—")
            self._emit({
                "type": "done",
                "cancelled": self.is_stopped(),
                "winner": final_winner,
                "base": base_res,
                "tspu_pct": tspu_pct,
                "tspu_verdict": tspu_verdict,
                "hard_provider": hard_provider or (bool(final_winner) and final_winner["total_fails_all_runs"] > 0),
                "steps_done": step,
                "elapsed": int(time.time() - t0)
            })
        except Exception as e:
            self._emit({"type": "error", "message": str(e)})
        finally:
            self._stop_winws(full=True)
            if self._manage_hosts_fn:
                try:
                    self._manage_hosts_fn(False)
                except Exception:
                    pass
