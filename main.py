"""
main.py
NETWATCH - Network Monitor
A pure-Python TUI network monitoring dashboard built with Textual.
"""

import asyncio
from collections import deque

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Header, Footer, DataTable, Static, RichLog
from textual.reactive import reactive

from monitor import load_hosts, add_host, delete_host, async_ping, check_alert
from database import init_db, save_metric, get_history, prune_old
from models import sparkline, Alert

REFRESH_SECONDS = 5
HISTORY_POINTS = 20
MAX_ALERTS = 50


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

    #servers {
        height: 1fr;
    }

    #history_title {
        height: 1;
        padding-left: 1;
        color: $text-muted;
    }

    #history {
        height: 8;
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
        ("d", "delete_host", "Delete Host"),
        ("r", "refresh", "Refresh"),
        ("q", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()

        yield Static("Online: 0 | Offline: 0 | Avg Latency: -- ms", id="summary")

        table = DataTable(id="servers")
        table.cursor_type = "row"
        table.add_columns("Name", "Host", "Status", "Latency", "Loss")
        yield table

        yield Static("LATENCY HISTORY (select a row)", id="history_title")
        yield Static("", id="history")

        yield Static("ALERTS", id="alerts_title")
        yield RichLog(id="alerts", max_lines=MAX_ALERTS, wrap=False)

        yield Footer()

    def on_mount(self) -> None:
        init_db()
        self._history_cache: dict[str, deque] = {}
        self.load_table()
        self.set_interval(REFRESH_SECONDS, self.refresh_servers)
        # kick off an immediate first refresh instead of waiting 5s
        self.call_after_refresh(self.refresh_servers)

    def load_table(self) -> None:
        table = self.query_one("#servers", DataTable)
        table.clear()
        for h in load_hosts():
            table.add_row(
                h["name"], h["host"], "Checking...", "--", "--", key=h["host"]
            )

    async def refresh_servers(self) -> None:
        hosts = load_hosts()
        if not hosts:
            return

        tasks = [async_ping(h["host"]) for h in hosts]
        results = await asyncio.gather(*tasks)

        table = self.query_one("#servers", DataTable)

        online = 0
        latencies = []

        for h, result in zip(hosts, results):
            status = result["status"]
            latency = result["latency"]
            loss = result["packet_loss"]

            if status == "UP":
                online += 1
            if latency is not None:
                latencies.append(latency)

            latency_str = f"{latency:.0f} ms" if latency is not None else "--"
            status_str = ("● UP" if status == "UP" else "● DOWN")

            try:
                table.update_cell(h["host"], "Status", status_str)
                table.update_cell(h["host"], "Latency", latency_str)
                table.update_cell(h["host"], "Loss", f"{loss:.0f}%")
            except Exception:
                pass  # row may have been deleted mid-refresh

            save_metric(h["host"], status, latency, loss)

            alert_msg = check_alert(h["name"], result)
            if alert_msg:
                self.log_alert(alert_msg)

        offline = len(hosts) - online
        avg_latency = sum(latencies) / len(latencies) if latencies else 0

        summary = self.query_one("#summary", Static)
        summary.update(
            f"Online: {online} | Offline: {offline} | Avg Latency: {avg_latency:.0f} ms"
        )

        prune_old()
        self.refresh_history_panel()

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
            panel.update(f"{host}   {spark}   (last {len(history)} readings, latest {history[-1]:.0f} ms)")
        else:
            panel.update(f"{host}   no data yet...")

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        self.refresh_history_panel()

    # ---- Actions ----

    def action_refresh(self) -> None:
        self.run_worker(self.refresh_servers(), exclusive=True)

    def action_add_host(self) -> None:
        from screens.add_host import AddHostScreen

        def handle_result(result):
            if result:
                name, host = result
                add_host(name, host)
                self.load_table()
                self.log_alert(f"Added host {name} ({host})")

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
        self.load_table()
        self.log_alert(f"Removed host {host}")


if __name__ == "__main__":
    app = NetWatch()
    app.run()
