"""GUI localization utility."""

import json
import os
from enum import Enum


class GuiMessage(Enum):
    """All possible GUI text elements and messages."""

    # Menu items
    ABOUT_TITLE = 1
    ABOUT_TEXT = 2
    EDIT_NO_FILE = 3
    RELOAD_MISSING = 4
    RELOAD_UP_TO_DATE = 5

    # Simulation
    NO_ACTIVE_SIM = 6

    # Monitors & Switches
    INVALID_NAME = 7
    ADD_SUCCESS = 8
    ZAP_SUCCESS = 9
    ZAP_ERROR = 10
    SWITCH_FLIPPED = 11

    # Titles
    TITLE_ERROR = 12
    TITLE_SUCCESS = 13
    TITLE_INFO = 14

    CANVAS_REDRAWN = 15


class GuiTranslator:
    """Loads GUI localization strings and formats them."""

    def __init__(self, language_code: str = "en") -> None:
        """Instantiate the translator and load the language file."""
        self.language = language_code

        msgs_path: str = os.path.join(
            os.path.dirname(__file__), "locales", f"gui_{language_code}.json"
        )

        try:
            with open(msgs_path, "r", encoding="utf-8") as f:
                raw_msgs: dict[str, str] = json.load(f)

            self.messages: dict[GuiMessage, str] = {
                GuiMessage[key]: val for key, val in raw_msgs.items()
            }
        except FileNotFoundError:
            print(f"Warning: Localization file gui_{language_code}.json not found.")
            self.messages = {}

    def get(self, msg_type: GuiMessage, **msg_kwargs: str) -> str:
        """Fetch and format a string using the Enum."""
        if msg_type not in self.messages:
            return f"[{msg_type.name} MISSING]"

        text_template = self.messages[msg_type]
        return text_template.format(**msg_kwargs)
