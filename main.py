"""
main.py
NETWATCH - Network Monitor
A pure-Python TUI network monitoring dashboard built with Textual.

Features:
  - Multi-protocol: Ping, TCP, HTTP, DNS
  - Per-host custom thresholds
  - Traceroute on failure (background)
  - Sorting (S key), Pause/Resume (P key)
  - Detailed 24h view (Enter), Help screen (?)
  - CSV export (E key)
  - Notifications: Telegram, Discord, Slack, Email
"""

import asyncio
from collections import deque

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Header, Footer, DataTable, Static, RichLog
from textual.reactive import reactive

from monitor import (
    load_hosts, add_host, delete_host, async_check, check_alert,
    async_traceroute,
)
from database import init_db, save_metric, get_history, prune_old
from models import sparkline, Alert
from notifications import send_alert as notify
from export import export_to_csv

REFRESH_SECONDS = 5
HISTORY_POINTS = 20
MAX_ALERTS = 100

# Sort modes cycle: 0 = default, 1 = latency desc, 2 = status (DOWN first)
SORT_MODES = ["Default", "Latency ▼", "Status (DOWN↑)"]


class NetWatch(App):
    """NETWATCH main application."""

    TITLE = "NETWATCH - Network Monitor"

    CSS = """
    #summary {
        height: 3;
        content-align: center middle;
        background: $panel;
        text-style: bold;
    }

    #sort_label {
        height: 1;
        padding-left: 1;
        color: $text-muted;
        text-align: right;
    }

    #servers {
        height: 1fr;
    }

    #history_title {
        height: 1;
        padding-left: 1;
        color: $text-muted;
    }

    #history {
        height: 5;
        border-top: solid $accent;
        padding: 0 1;
    }

    #alerts_title {
        height: 1;
        padding-left: 1;
        color: $text-muted;
    }

    #alerts {
        height: 8;
        border-top: solid $accent;
    }
    """

    BINDINGS = [
        ("a", "add_host", "Add Host"),
        ("d", "delete_host", "Delete"),
        ("r", "refresh", "Refresh"),
        ("s", "sort", "Sort"),
        ("p", "pause_host", "Pause/Resume"),
        ("e", "export", "Export CSV"),
        ("enter", "detailed_view", "Detail View"),
        ("question_mark", "help", "Help"),
        ("q", "quit", "Quit"),
    ]

    _sort_mode: int = 0

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Online: 0 | Offline: 0 | Avg Latency: -- ms | Uptime: --%", id="summary")
        yield Static(f"Sort: {SORT_MODES[0]}  (Press S to cycle)", id="sort_label")

        table = DataTable(id="servers")
        table.cursor_type = "row"
        table.add_columns("Name", "Host", "Type", "Status", "Latency", "Loss/Info", "Uptime %")
        yield table

        yield Static("LATENCY HISTORY (select a row)", id="history_title")
        yield Static("", id="history")

        yield Static("ALERTS", id="alerts_title")
        yield RichLog(id="alerts", max_lines=MAX_ALERTS, wrap=False)

        yield Footer()

    def on_mount(self) -> None:
        init_db()
        self._history_cache: dict[str, deque] = {}
        # paused hosts set — stores host strings
        self._paused: set[str] = set()
        # uptime tracking: {host: [total_checks, up_checks]}
        self._uptime: dict[str, list[int]] = {}
        # last known result per host (for traceroute dedup)
        self._last_status: dict[str, str] = {}
        self.load_table()
        self.set_interval(REFRESH_SECONDS, self.refresh_servers)
        self.call_after_refresh(self.refresh_servers)

    # ------------------------------------------------------------------
    # Table management
    # ------------------------------------------------------------------

    def load_table(self) -> None:
        table = self.query_one("#servers", DataTable)
        table.clear()
        for h in load_hosts():
            check_type = h.get("type", "ping").upper()
            table.add_row(
                h["name"], h["host"], check_type,
                "Checking…", "--", "--", "--%",
                key=h["host"],
            )

    # ------------------------------------------------------------------
    # Refresh cycle
    # ------------------------------------------------------------------

    async def refresh_servers(self) -> None:
        hosts = load_hosts()
        if not hosts:
            return

        # Only refresh hosts that are NOT paused
        active = [h for h in hosts if h["host"] not in self._paused]
        if not active:
            return

        tasks = [async_check(h) for h in active]
        results = await asyncio.gather(*tasks)

        table = self.query_one("#servers", DataTable)

        online = 0
        latencies = []

        for h, result in zip(active, results):
            host_key = h["host"]
            status = result["status"]
            latency = result["latency"]
            loss = result["packet_loss"]
            extra = result.get("extra", "")

            # Uptime tracking
            if host_key not in self._uptime:
                self._uptime[host_key] = [0, 0]
            self._uptime[host_key][0] += 1
            if status == "UP":
                self._uptime[host_key][1] += 1
                online += 1
            if latency is not None:
                latencies.append(latency)

            total, up = self._uptime[host_key]
            uptime_pct = f"{(up / total * 100):.1f}%" if total else "--%"
            latency_str = f"{latency:.0f} ms" if latency is not None else "--"
            status_str = "● UP" if status == "UP" else "● DOWN"
            info_str = extra if extra else f"{loss:.0f}%"

            try:
                table.update_cell(host_key, "Status", status_str)
                table.update_cell(host_key, "Latency", latency_str)
                table.update_cell(host_key, "Loss/Info", info_str)
                table.update_cell(host_key, "Uptime %", uptime_pct)
            except Exception:
                pass

            save_metric(host_key, status, latency, loss)

            alert_msg = check_alert(h["name"], result, h)
            if alert_msg:
                self.log_alert(alert_msg)
                # Only notify externally on DOWN and only on transition
                if status == "DOWN" and self._last_status.get(host_key) != "DOWN":
                    notify(alert_msg)
                    # Trigger traceroute in background
                    self.run_worker(self._traceroute_worker(h["name"], host_key), exclusive=False)

            self._last_status[host_key] = status

        offline = len(hosts) - online
        avg_latency = sum(latencies) / len(latencies) if latencies else 0
        total_checks = sum(v[0] for v in self._uptime.values())
        total_up = sum(v[1] for v in self._uptime.values())
        overall_uptime = f"{(total_up / total_checks * 100):.1f}%" if total_checks else "--%"

        summary = self.query_one("#summary", Static)
        summary.update(
            f"Online: {online} | Offline: {offline} | "
            f"Avg Latency: {avg_latency:.0f} ms | Uptime: {overall_uptime}"
        )

        prune_old()
        self.refresh_history_panel()
        self._apply_sort()

    # ------------------------------------------------------------------
    # Traceroute worker
    # ------------------------------------------------------------------

    async def _traceroute_worker(self, name: str, host: str) -> None:
        self.log_alert(f"Running traceroute for {name}…")
        output = await async_traceroute(host)
        lines = output.splitlines()[:10]  # show first 10 hops in alerts
        log = self.query_one("#alerts", RichLog)
        log.write(f"[b]Traceroute → {name}[/b]")
        for line in lines:
            log.write(f"  {line}")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def log_alert(self, message: str) -> None:
        alert = Alert.now(message)
        log = self.query_one("#alerts", RichLog)
        log.write(alert.render())

    def refresh_history_panel(self) -> None:
        table = self.query_one("#servers", DataTable)
        if table.row_count == 0:
            return
        try:
            row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
            host = row_key.value
        except Exception:
            return

        history = get_history(host, HISTORY_POINTS)
        panel = self.query_one("#history", Static)
        if history:
            spark = sparkline(history)
            latest = history[-1]
            panel.update(
                f"{host}   {spark}   "
                f"(last {len(history)} readings, latest {latest:.0f} ms)"
            )
        else:
            panel.update(f"{host}   no data yet…")

    def _apply_sort(self) -> None:
        """Re-sort the DataTable rows based on current _sort_mode."""
        table = self.query_one("#servers", DataTable)
        if self._sort_mode == 0:
            return  # Default: no sort needed
        elif self._sort_mode == 1:
            # Sort by Latency descending (highest latency first)
            table.sort("Latency", reverse=True)
        elif self._sort_mode == 2:
            # Sort by Status: DOWN rows first
            table.sort("Status")

    def _get_selected_host_entry(self) -> dict | None:
        table = self.query_one("#servers", DataTable)
        if table.row_count == 0:
            return None
        try:
            row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
            host_str = row_key.value
            for h in load_hosts():
                if h["host"] == host_str:
                    return h
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        self.refresh_history_panel()

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def action_refresh(self) -> None:
        self.run_worker(self.refresh_servers(), exclusive=True)

    def action_sort(self) -> None:
        self._sort_mode = (self._sort_mode + 1) % len(SORT_MODES)
        label = self.query_one("#sort_label", Static)
        label.update(f"Sort: {SORT_MODES[self._sort_mode]}  (Press S to cycle)")
        self._apply_sort()

    def action_pause_host(self) -> None:
        entry = self._get_selected_host_entry()
        if not entry:
            return
        host = entry["host"]
        if host in self._paused:
            self._paused.discard(host)
            self.log_alert(f"Resumed monitoring: {entry['name']}")
        else:
            self._paused.add(host)
            self.log_alert(f"Paused monitoring: {entry['name']}")

    def action_export(self) -> None:
        try:
            path = export_to_csv()
            self.log_alert(f"Exported → {path}")
        except Exception as e:
            self.log_alert(f"Export failed: {e}")

    def action_detailed_view(self) -> None:
        entry = self._get_selected_host_entry()
        if not entry:
            return
        from screens.detailed_view import DetailedViewScreen
        self.push_screen(DetailedViewScreen(entry))

    def action_help(self) -> None:
        from screens.help import HelpScreen
        self.push_screen(HelpScreen())

    def action_add_host(self) -> None:
        from screens.add_host import AddHostScreen

        def handle_result(result):
            if result:
                add_host(
                    name=result["name"],
                    host=result["host"],
                    check_type=result.get("type", "ping"),
                    port=result.get("port"),
                    max_latency=result.get("max_latency"),
                    max_loss=result.get("max_loss"),
                )
                self.load_table()
                self.log_alert(f"Added host {result['name']} ({result['host']}) [{result.get('type','ping').upper()}]")

        self.push_screen(AddHostScreen(), handle_result)

    def action_delete_host(self) -> None:
        table = self.query_one("#servers", DataTable)
        if table.row_count == 0:
            return
        try:
            row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
            host = row_key.value
        except Exception:
            return

        delete_host(host)
        self._paused.discard(host)
        self._uptime.pop(host, None)
        self._last_status.pop(host, None)
        self.load_table()
        self.log_alert(f"Removed host {host}")


if __name__ == "__main__":
    app = NetWatch()
    app.run()
