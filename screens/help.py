"""
screens/help.py
Help modal showing all keyboard shortcuts and supported protocol types.
"""

from textual.screen import ModalScreen
from textual.widgets import Static, Button
from textual.containers import Vertical
from textual.app import ComposeResult


HELP_TEXT = """
[b cyan]NETWATCH — Keyboard Shortcuts[/b cyan]

  [b green]A[/b green]      Add a new host (supports Ping, TCP, HTTP, DNS)
  [b green]D[/b green]      Delete the selected host
  [b green]R[/b green]      Force an immediate refresh of all hosts
  [b green]S[/b green]      Sort table (cycles: Default → Latency ↑ → Status)
  [b green]P[/b green]      Pause / Resume monitoring of the selected host
  [b green]E[/b green]      Export all history to CSV file
  [b green]Enter[/b green]  Open detailed 24h view for the selected host
  [b green]?[/b green]      Show this help screen
  [b green]Q[/b green]      Quit

[b cyan]Supported Protocol Types[/b cyan]

  [b]Ping[/b]   ICMP ping — standard reachability check
  [b]TCP[/b]    TCP port check — verifies a port is open (e.g. SSH:22, DB:5432)
  [b]HTTP[/b]   HTTP/HTTPS check — gets status code + response time
  [b]DNS[/b]    DNS resolution check — measures name resolution latency

[b cyan]Notifications[/b cyan]

  Edit [b]config/notifications.json[/b] to enable:
  • Telegram bot alerts
  • Discord / Slack webhooks
  • Email (SMTP) alerts
"""


class HelpScreen(ModalScreen):
    """Popup showing keyboard shortcuts and usage info."""

    CSS = """
    HelpScreen {
        align: center middle;
    }

    #help_panel {
        width: 65;
        height: auto;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }

    #close_row {
        margin-top: 1;
        align: right middle;
        height: auto;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="help_panel"):
            yield Static(HELP_TEXT)
            with Vertical(id="close_row"):
                yield Button("Close  [Esc / ?]", variant="primary", id="close")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss()

    def on_key(self, event) -> None:
        if event.key in ("escape", "question_mark"):
            self.dismiss()
