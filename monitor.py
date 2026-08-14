"""
monitor.py
Core monitoring engine: ping hosts, parse latency/packet loss,
load/save the host list, and evaluate alert rules.
"""

import json
import re
import subprocess
import platform
from pathlib import Path

HOSTS_FILE = Path("config/hosts.json")

# Alert thresholds
HIGH_LATENCY_MS = 150
HIGH_PACKET_LOSS_PCT = 20


def _ping_command(host: str, count: int = 4, timeout: int = 2):
    """Build the correct ping command for the current OS."""
    system = platform.system().lower()
    if system == "windows":
        # Windows: -n count, -w timeout(ms)
        return ["ping", "-n", str(count), "-w", str(timeout * 1000), host]
    # Linux / macOS: -c count, -W timeout(seconds)
    return ["ping", "-c", str(count), "-W", str(timeout), host]


def ping_host(host: str) -> dict:
    """
    Ping a host and return status, latency (ms) and packet loss (%).
    Works cross-platform (Linux/macOS/Windows) by parsing the
    respective ping output formats.
    """
    try:
        result = subprocess.run(
            _ping_command(host),
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return {"status": "DOWN", "latency": None, "packet_loss": 100.0}

    output = result.stdout

    # --- Packet loss ---
    loss_match = re.search(r"(\d+(?:\.\d+)?)%\s*(?:packet )?loss", output)
    packet_loss = float(loss_match.group(1)) if loss_match else 100.0

    # --- Latency (average) ---
    latency = None

    # Linux/macOS: "rtt min/avg/max/mdev = 20.1/23.4/30.2/2.1 ms"
    linux_match = re.search(r"[=/]\s*([\d.]+)/([\d.]+)/([\d.]+)", output)
    if linux_match:
        latency = float(linux_match.group(2))
    else:
        # Windows: "Average = 23ms"
        win_match = re.search(r"Average\s*=\s*(\d+)\s*ms", output)
        if win_match:
            latency = float(win_match.group(1))
        else:
            # Fallback: single "time=xx ms" match
            single_match = re.search(r"time[=<]([\d.]+)\s*ms", output)
            if single_match:
                latency = float(single_match.group(1))

    status = "UP" if packet_loss < 100 else "DOWN"

    return {
        "status": status,
        "latency": latency,
        "packet_loss": packet_loss,
    }


async def async_ping(host: str) -> dict:
    """Async wrapper so ping_host (blocking) doesn't freeze the TUI."""
    import asyncio
    return await asyncio.to_thread(ping_host, host)


def load_hosts() -> list:
    """Read config/hosts.json. Creates a default file if missing."""
    if not HOSTS_FILE.exists():
        HOSTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        default = [
            {"name": "Google", "host": "google.com"},
            {"name": "Google DNS", "host": "8.8.8.8"},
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


def add_host(name: str, host: str) -> list:
    hosts = load_hosts()
    hosts.append({"name": name, "host": host})
    save_hosts(hosts)
    return hosts


def delete_host(host: str) -> list:
    hosts = load_hosts()
    hosts = [h for h in hosts if h["host"] != host]
    save_hosts(hosts)
    return hosts


def check_alert(name: str, result: dict) -> str | None:
    """Return an alert message if this result breaches a threshold, else None."""
    if result["status"] == "DOWN":
        return f"{name} is DOWN"

    if result["latency"] is not None and result["latency"] > HIGH_LATENCY_MS:
        return f"{name} high latency: {result['latency']:.0f}ms"

    if result["packet_loss"] > HIGH_PACKET_LOSS_PCT:
        return f"{name} high packet loss: {result['packet_loss']:.0f}%"

    return None


if __name__ == "__main__":
    # Quick manual test — run: python monitor.py
    for h in load_hosts():
        r = ping_host(h["host"])
        print(h["name"], h["host"], r)
