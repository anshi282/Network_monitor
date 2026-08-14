"""
monitor.py
Core monitoring engine: supports ICMP ping, TCP port check, HTTP/HTTPS check,
and DNS resolution. Also handles host config, per-host thresholds, alert rules,
and traceroute on failure.
"""

import asyncio
import json
import platform
import re
import socket
import subprocess
import time
from pathlib import Path

try:
    import requests as _requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

HOSTS_FILE = Path("config/hosts.json")

# Global fallback alert thresholds (used when host has no custom values)
DEFAULT_HIGH_LATENCY_MS = 150
DEFAULT_HIGH_PACKET_LOSS_PCT = 20


# ---------------------------------------------------------------------------
# Host config helpers
# ---------------------------------------------------------------------------

def load_hosts() -> list:
    """Read config/hosts.json. Creates a default file if missing."""
    if not HOSTS_FILE.exists():
        HOSTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        default = [
            {"name": "Google", "host": "google.com", "type": "ping"},
            {"name": "Google DNS", "host": "8.8.8.8", "type": "ping"},
            {"name": "GitHub HTTPS", "host": "https://github.com", "type": "http"},
        ]
        save_hosts(default)
        return default

    with open(HOSTS_FILE, "r") as f:
        return json.load(f)


def save_hosts(hosts: list) -> None:
    """Persist the host list back to config/hosts.json."""
    HOSTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HOSTS_FILE, "w") as f:
        json.dump(hosts, f, indent=4)


def add_host(name: str, host: str, check_type: str = "ping",
             port: int = None, max_latency: int = None, max_loss: int = None) -> list:
    hosts = load_hosts()
    entry = {"name": name, "host": host, "type": check_type}
    if port is not None:
        entry["port"] = port
    if max_latency is not None:
        entry["max_latency"] = max_latency
    if max_loss is not None:
        entry["max_loss"] = max_loss
    hosts.append(entry)
    save_hosts(hosts)
    return hosts


def delete_host(host: str) -> list:
    hosts = load_hosts()
    hosts = [h for h in hosts if h["host"] != host]
    save_hosts(hosts)
    return hosts


# ---------------------------------------------------------------------------
# Protocol checks
# ---------------------------------------------------------------------------

def _ping_command(host: str, count: int = 4, timeout: int = 2):
    """Build the correct ping command for the current OS."""
    system = platform.system().lower()
    if system == "windows":
        return ["ping", "-n", str(count), "-w", str(timeout * 1000), host]
    return ["ping", "-c", str(count), "-W", str(timeout), host]


def ping_host(host: str) -> dict:
    """
    ICMP Ping check. Returns status, latency (ms), packet_loss (%).
    """
    try:
        result = subprocess.run(
            _ping_command(host),
            capture_output=True, text=True, timeout=10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return {"status": "DOWN", "latency": None, "packet_loss": 100.0, "extra": ""}

    output = result.stdout

    # Packet loss
    loss_match = re.search(r"(\d+(?:\.\d+)?)%\s*(?:packet )?loss", output)
    packet_loss = float(loss_match.group(1)) if loss_match else 100.0

    # Latency (average)
    latency = None
    linux_match = re.search(r"[=/]\s*([\d.]+)/([\d.]+)/([\d.]+)", output)
    if linux_match:
        latency = float(linux_match.group(2))
    else:
        win_match = re.search(r"Average\s*=\s*(\d+)\s*ms", output)
        if win_match:
            latency = float(win_match.group(1))
        else:
            single_match = re.search(r"time[=<]([\d.]+)\s*ms", output)
            if single_match:
                latency = float(single_match.group(1))

    status = "UP" if packet_loss < 100 else "DOWN"
    return {"status": status, "latency": latency, "packet_loss": packet_loss, "extra": ""}


def tcp_check(host: str, port: int) -> dict:
    """
    TCP port check. Returns status and connection time in ms.
    """
    start = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=5):
            latency = (time.monotonic() - start) * 1000
            return {"status": "UP", "latency": latency, "packet_loss": 0.0, "extra": f"port {port}"}
    except (socket.timeout, ConnectionRefusedError, OSError):
        return {"status": "DOWN", "latency": None, "packet_loss": 100.0, "extra": f"port {port}"}


def http_check(url: str) -> dict:
    """
    HTTP/HTTPS check. Returns status code and response time.
    """
    if not _HAS_REQUESTS:
        return {"status": "DOWN", "latency": None, "packet_loss": 100.0, "extra": "requests not installed"}
    try:
        start = time.monotonic()
        resp = _requests.get(url, timeout=10, allow_redirects=True)
        latency = (time.monotonic() - start) * 1000
        status = "UP" if resp.status_code < 400 else "DOWN"
        return {"status": status, "latency": latency, "packet_loss": 0.0, "extra": str(resp.status_code)}
    except Exception as e:
        return {"status": "DOWN", "latency": None, "packet_loss": 100.0, "extra": str(e)[:30]}


def dns_check(domain: str) -> dict:
    """
    DNS resolution check. Measures how long it takes to resolve a hostname.
    """
    start = time.monotonic()
    try:
        socket.gethostbyname(domain)
        latency = (time.monotonic() - start) * 1000
        return {"status": "UP", "latency": latency, "packet_loss": 0.0, "extra": "DNS OK"}
    except socket.gaierror:
        return {"status": "DOWN", "latency": None, "packet_loss": 100.0, "extra": "DNS FAIL"}


def check_host(host_entry: dict) -> dict:
    """
    Route to the correct check function based on host 'type'.
    host_entry keys: name, host, type (ping/tcp/http/dns), port (optional)
    """
    check_type = host_entry.get("type", "ping").lower()
    target = host_entry["host"]

    if check_type == "tcp":
        port = host_entry.get("port", 80)
        return tcp_check(target, port)
    elif check_type == "http":
        return http_check(target)
    elif check_type == "dns":
        return dns_check(target)
    else:
        return ping_host(target)


async def async_check(host_entry: dict) -> dict:
    """Async wrapper so checks never freeze the TUI."""
    return await asyncio.to_thread(check_host, host_entry)


# ---------------------------------------------------------------------------
# Traceroute
# ---------------------------------------------------------------------------

def run_traceroute(host: str) -> str:
    """
    Run a traceroute to a host and return the output as a string.
    Automatically uses 'traceroute' on Linux/macOS and 'tracert' on Windows.
    """
    system = platform.system().lower()
    cmd = ["tracert", "-d", "-w", "1000", host] if system == "windows" \
        else ["traceroute", "-n", "-w", "2", "-m", "20", host]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return result.stdout.strip() or result.stderr.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
        return f"traceroute failed: {e}"


async def async_traceroute(host: str) -> str:
    """Non-blocking traceroute."""
    return await asyncio.to_thread(run_traceroute, host)


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

def check_alert(name: str, result: dict, host_entry: dict = None) -> str | None:
    """
    Return an alert message if this result breaches a threshold, else None.
    Uses per-host thresholds if defined, otherwise falls back to global defaults.
    """
    high_latency = DEFAULT_HIGH_LATENCY_MS
    high_loss = DEFAULT_HIGH_PACKET_LOSS_PCT

    if host_entry:
        if "max_latency" in host_entry:
            high_latency = host_entry["max_latency"]
        if "max_loss" in host_entry:
            high_loss = host_entry["max_loss"]

    if result["status"] == "DOWN":
        return f"{name} is DOWN"

    if result["latency"] is not None and result["latency"] > high_latency:
        return f"{name} high latency: {result['latency']:.0f}ms"

    if result["packet_loss"] > high_loss:
        return f"{name} high packet loss: {result['packet_loss']:.0f}%"

    return None


if __name__ == "__main__":
    # Quick manual test — run: python monitor.py
    for h in load_hosts():
        r = check_host(h)
        print(h["name"], h["host"], r)
