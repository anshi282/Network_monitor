"""
screens/add_host.py
Modal dialog for adding a new host to monitor.
"""

from textual.screen import ModalScreen
from textual.widgets import Input, Button, Label
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult


class AddHostScreen(ModalScreen):
    """Popup form: Name + Host/IP -> returns (name, host) or None."""

    CSS = """
    AddHostScreen {
        align: center middle;
    }

    #dialog {
        width: 50;
        height: auto;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }

    #dialog Label {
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
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label("ADD HOST", id="title")
            yield Label("Name")
            yield Input(placeholder="My Server", id="name_input")
            yield Label("Host / IP")
            yield Input(placeholder="192.168.1.10", id="host_input")
            with Horizontal(id="buttons"):
                yield Button("Add", variant="success", id="add")
                yield Button("Cancel", variant="error", id="cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "add":
            name = self.query_one("#name_input", Input).value.strip()
            host = self.query_one("#host_input", Input).value.strip()
            if name and host:
                self.dismiss((name, host))
            else:
                self.dismiss(None)
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        # Enter key in the host field also submits the form
        name = self.query_one("#name_input", Input).value.strip()
        host = self.query_one("#host_input", Input).value.strip()
        if name and host:
            self.dismiss((name, host))
