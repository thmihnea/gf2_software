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
    MENU_RESET_VIEW = 21

    BOX_SIMULATION = 22
    LABEL_CYCLES = 23
    BTN_RUN = 24
    BTN_CONTINUE = 25

    BOX_SWITCHES = 26
    LABEL_ACTIVE_SWITCHES = 27
    STATE_ON = 28
    STATE_OFF = 29

    BOX_MONITORS = 30
    LABEL_ADD_SIGNAL = 31
    HINT_SIGNAL = 32
    BTN_ADD = 33
    LABEL_ACTIVE_MONITORS = 34
    BTN_ZAP = 35

    MSG_EXTERNAL_EDITOR = 36
    MSG_EDITOR_ERROR = 37
    MSG_COLD_RESTART = 38
    MSG_OSCILLATIONS = 39
    MSG_RESUMING = 40
    MSG_ADD_MONITOR_ERROR = 41
    MSG_RELOAD_SUCCESS_CANVAS = 42
    MSG_RELOAD_SUCCESS_BOX = 43
    TITLE_RELOAD_SUCCESS = 44
    MSG_RELOAD_ERROR_BOX = 45
    TITLE_PARSE_ERROR = 46
    MSG_RELOAD_ABORTED = 47
    MSG_VIEW_RESET = 48

    MOUSE_PRESSED = 49
    MOUSE_RELEASED = 50
    MOUSE_LEFT = 51
    MOUSE_DRAGGED = 52
    PAN_IS_NOW = 53
    MOUSE_WHEEL_NEG = 54
    MOUSE_WHEEL_POS = 55
    SPIN_VALUE = 56

    EDIT_FILE_MISSING = 57
    EDIT_NO_COMMAND = 58
    EDIT_PERMISSION_DENIED = 59
    EDIT_OS_ERROR = 60
    EDIT_UNKNOWN_ERROR = 61
    LABEL_LANGUAGE = 62


class GuiTranslator:
    """Loads GUI localization strings and formats them."""

    _MSGS_PATH: str = os.path.join(
        os.path.dirname(__file__), "locales", "messages.json"
    )

    def __init__(self, language_code: str = "en") -> None:
        """Instantiate the translator and load all languages from messages.json."""
        try:
            with open(self._MSGS_PATH, "r", encoding="utf-8") as f:
                self._all_msgs: dict[str, dict[str, str]] = json.load(f)
        except FileNotFoundError:
            print("Warning: messages.json not found.")
            self._all_msgs = {}

        self.available_languages: list[str] = list(self._all_msgs.keys())
        self.messages: dict[GuiMessage, str] = {}
        self.set_language(language_code)

    def set_language(self, language_code: str) -> None:
        """Switch to a different language, reloading all message strings."""
        raw_msgs = self._all_msgs.get(language_code, {})
        if not raw_msgs:
            print(f"Warning: Language '{language_code}' not found in messages.json.")
            return
        self.language = language_code
        self.messages = {GuiMessage[key]: val for key, val in raw_msgs.items()}

    def get(self, msg_type: GuiMessage, **msg_kwargs: str) -> str:
        """Fetch and format a string using the Enum."""
        if msg_type not in self.messages:
            return f"[{msg_type.name} MISSING]"

        text_template = self.messages[msg_type]
        return text_template.format(**msg_kwargs)
