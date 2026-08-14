# NETWATCH — Terminal Network Monitor

A pure-Python TUI network monitoring dashboard built with [Textual](https://textual.textualize.io/). No Docker, no Grafana, no web server — just your terminal.

```
╭──────────────────────────────────────────────────────────────╮
│                 NETWATCH - NETWORK MONITOR                   │
├──────────────────────────────────────────────────────────────┤
│  Online: 3 | Offline: 1 | Avg Latency: 34 ms                 │
├──────────────────────────────────────────────────────────────┤
│ Name          Host            Status     Latency    Loss     │
│ Google        google.com      ● UP        22 ms       0%     │
│ Google DNS    8.8.8.8         ● UP        18 ms       0%     │
│ GitHub        github.com      ● UP        43 ms       0%     │
│ Home Router   192.168.1.200   ● DOWN       --        100%    │
├──────────────────────────────────────────────────────────────┤
│ LATENCY HISTORY   google.com   ▁▁▂▃▂▁▇▂                      │
├──────────────────────────────────────────────────────────────┤
│ ALERTS                                                        │
│ 21:43:02  ⚠ Home Router is DOWN                               │
├──────────────────────────────────────────────────────────────┤
│ A Add Host   D Delete   R Refresh   Q Quit                   │
╰──────────────────────────────────────────────────────────────╯
```

## Features

- Live UP/DOWN status, latency, and packet loss per host (real `ping`, parsed cross-platform)
- Concurrent monitoring — all hosts pinged in parallel via `asyncio` + threads, so the UI never freezes
- Auto-refresh every 5 seconds
- Rolling latency history stored in SQLite, rendered as a sparkline for the selected host
- Alerting: DOWN, high latency (>150ms), high packet loss (>20%)
- Add/remove hosts from inside the app (persisted to `config/hosts.json`)

## Setup

Requires Python 3.9+ and a working `ping` command on your system.

```bash
git clone <this project>   # or just copy the netwatch/ folder
cd netwatch

python3 -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

## Run

```bash
python main.py
```

## Controls

| Key | Action       |
|-----|--------------|
| A   | Add a host   |
| D   | Delete the selected host (use arrow keys to select a row) |
| R   | Force an immediate refresh |
| Q   | Quit |

## Project structure

```
netwatch/
├── main.py            # Textual app / dashboard
├── monitor.py          # ping engine, host config, alert rules
├── database.py          # SQLite history storage
├── models.py            # sparkline + alert helpers
├── screens/
│   └── add_host.py       # "Add Host" modal
├── config/
│   └── hosts.json          # your monitored hosts
├── data/
│   └── netwatch.db          # created automatically on first run
└── requirements.txt
```

## Notes / roadmap

- `ping` (ICMP) is the core check, but some servers/firewalls block ICMP while still being reachable over TCP/HTTP. A `DOWN` reading doesn't always mean the service itself is down.
- Natural next steps: TCP port checks, HTTP status checks, response-time-only mode, CSV export, Telegram/webhook notifications.
