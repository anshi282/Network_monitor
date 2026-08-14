"""
screens/detailed_view.py
Full-screen modal showing the 24-hour latency history and logs for a specific host.
"""

from textual.screen import ModalScreen
from textual.widgets import Static, RichLog, Button, Label
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from database import get_history
from models import sparkline


class DetailedViewScreen(ModalScreen):
    """Full-screen host detail: large sparkline + all historical readings."""

    CSS = """
    DetailedViewScreen {
        align: center middle;
    }

    #panel {
        width: 90%;
        height: 80%;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }

    #host_title {
        text-style: bold;
        color: $accent;
        text-align: center;
        height: 3;
        content-align: center middle;
    }

    #spark_label {
        color: $text-muted;
        margin-top: 1;
        text-style: bold;
    }

    #spark {
        height: 5;
        border: solid $panel;
        padding: 1;
        overflow: hidden;
    }

    #log_label {
        color: $text-muted;
        margin-top: 1;
        text-style: bold;
    }

    #log {
        height: 1fr;
        border: solid $panel;
    }

    #close_btn {
        margin-top: 1;
        align: right middle;
        height: auto;
    }
    """

    def __init__(self, host_entry: dict, **kwargs):
        super().__init__(**kwargs)
        self._host_entry = host_entry

    def compose(self) -> ComposeResult:
        host = self._host_entry.get("host", "")
        name = self._host_entry.get("name", host)
        check_type = self._host_entry.get("type", "ping").upper()

        with Vertical(id="panel"):
            yield Static(f"[b]{name}[/b]  ({host})  [{check_type}]", id="host_title")

            yield Label("LATENCY SPARKLINE — Last 60 readings", id="spark_label")
            yield Static("", id="spark")

            yield Label("HISTORY — Latency readings (ms), newest first", id="log_label")
            yield RichLog(id="log", max_lines=200, wrap=False)

            with Horizontal(id="close_btn"):
                yield Button("Close  [Esc]", variant="error", id="close")

    def on_mount(self) -> None:
        host = self._host_entry.get("host", "")
        history = get_history(host, limit=60)

        spark_widget = self.query_one("#spark", Static)
        log_widget = self.query_one("#log", RichLog)

        if history:
            spark = sparkline(history)
            # Render a large multi-line sparkline by duplicating for height
            spark_widget.update(f"{spark}\n{spark}")
            for i, val in enumerate(reversed(history)):
                bar = "█" * min(int(val / 5), 40)
                log_widget.write(f"  [{i+1:3d}]  {val:7.1f} ms  {bar}")
        else:
            spark_widget.update("No data recorded yet.")
            log_widget.write("No historical data available for this host.")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close":
            self.dismiss()

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss()
