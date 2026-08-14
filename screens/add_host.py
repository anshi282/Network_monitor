"""
screens/add_host.py
Modal dialog for adding a new host to monitor.
Supports protocol selection (ping/tcp/http/dns), port, and custom thresholds.
"""

from textual.screen import ModalScreen
from textual.widgets import Input, Button, Label, Select
from textual.containers import Vertical, Horizontal, ScrollableContainer
from textual.app import ComposeResult


PROTOCOL_OPTIONS = [
    ("Ping (ICMP)", "ping"),
    ("TCP Port Check", "tcp"),
    ("HTTP / HTTPS", "http"),
    ("DNS Resolution", "dns"),
]


class AddHostScreen(ModalScreen):
    """Popup form: Name + Host/IP + Protocol + Thresholds -> returns dict or None."""

    CSS = """
    AddHostScreen {
        align: center middle;
    }

    #dialog {
        width: 60;
        height: auto;
        max-height: 90vh;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }

    #dialog Label {
        margin-top: 1;
    }

    #title {
        text-style: bold;
        color: $accent;
    }

    #section_title {
        text-style: bold;
        color: $text-muted;
        margin-top: 1;
    }

    #buttons {
        margin-top: 1;
        align: right middle;
        height: auto;
    }

    #buttons Button {
        margin-left: 1;
    }

    Select {
        width: 100%;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label("ADD HOST", id="title")

            yield Label("Name")
            yield Input(placeholder="My Server", id="name_input")

            yield Label("Host / IP / URL")
            yield Input(placeholder="192.168.1.10  or  https://example.com", id="host_input")

            yield Label("Protocol")
            yield Select(PROTOCOL_OPTIONS, value="ping", id="type_select")

            yield Label("Port (TCP only, leave blank for others)")
            yield Input(placeholder="22  /  80  /  5432", id="port_input")

            yield Label("─── Custom Alert Thresholds (optional) ───", id="section_title")

            yield Label("Max Latency (ms, blank = 150)")
            yield Input(placeholder="150", id="latency_input")

            yield Label("Max Packet Loss % (blank = 20)")
            yield Input(placeholder="20", id="loss_input")

            with Horizontal(id="buttons"):
                yield Button("Add", variant="success", id="add")
                yield Button("Cancel", variant="error", id="cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "add":
            result = self._build_result()
            self.dismiss(result)
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        result = self._build_result()
        if result:
            self.dismiss(result)

    def _build_result(self):
        name = self.query_one("#name_input", Input).value.strip()
        host = self.query_one("#host_input", Input).value.strip()
        if not name or not host:
            return None

        check_type = self.query_one("#type_select", Select).value or "ping"
        port_str = self.query_one("#port_input", Input).value.strip()
        latency_str = self.query_one("#latency_input", Input).value.strip()
        loss_str = self.query_one("#loss_input", Input).value.strip()

        port = int(port_str) if port_str.isdigit() else None
        max_latency = int(latency_str) if latency_str.isdigit() else None
        max_loss = int(loss_str) if loss_str.isdigit() else None

        return {
            "name": name,
            "host": host,
            "type": check_type,
            "port": port,
            "max_latency": max_latency,
            "max_loss": max_loss,
        }
