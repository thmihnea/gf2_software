"""GUI localization utility."""

import json
import os
from enum import Enum


class GuiMessage(Enum):
    """All GUI text elements and messages."""

    ABOUT_TITLE = 1
    ABOUT_TEXT = 2
    EDIT_NO_FILE = 3
    RELOAD_MISSING = 4
    RELOAD_UP_TO_DATE = 5
    NO_ACTIVE_SIM = 6
    INVALID_NAME = 7
    ADD_SUCCESS = 8
    ZAP_SUCCESS = 9
    ZAP_ERROR = 10
    SWITCH_FLIPPED = 11
    TITLE_ERROR = 12
    TITLE_SUCCESS = 13
    TITLE_INFO = 14
    CANVAS_REDRAWN = 15

    MENU_FILE = 16
    MENU_ABOUT = 17
    MENU_EDIT = 18
    MENU_RELOAD = 19
    MENU_EXIT = 20

    BOX_SIMULATION = 21
    LABEL_CYCLES = 22
    BTN_RUN = 23
    BTN_CONTINUE = 24

    BOX_SWITCHES = 25
    LABEL_ACTIVE_SWITCHES = 26
    STATE_ON = 27
    STATE_OFF = 28

    BOX_MONITORS = 29
    LABEL_ADD_SIGNAL = 30
    HINT_SIGNAL = 31
    BTN_ADD = 32
    LABEL_ACTIVE_MONITORS = 33
    BTN_ZAP = 34

    MSG_EXTERNAL_EDITOR = 35
    MSG_EDITOR_ERROR = 36
    MSG_COLD_RESTART = 37
    MSG_OSCILLATIONS = 38
    MSG_RESUMING = 39
    MSG_ADD_MONITOR_ERROR = 40
    MSG_RELOAD_SUCCESS_CANVAS = 41
    MSG_RELOAD_SUCCESS_BOX = 42
    TITLE_RELOAD_SUCCESS = 43
    MSG_RELOAD_ERROR_BOX = 44
    TITLE_PARSE_ERROR = 45
    MSG_RELOAD_ABORTED = 46

    MOUSE_PRESSED = 47
    MOUSE_RELEASED = 48
    MOUSE_LEFT = 49
    MOUSE_DRAGGED = 50
    PAN_IS_NOW = 51
    MOUSE_WHEEL_NEG = 52
    MOUSE_WHEEL_POS = 53
    SPIN_VALUE = 54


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
