"""
This is a GUI localisation utility.

It contains ordered enumerated messages. The idea
is that we store messages as an enum after they have
been loaded from the corresponding messages.json file.

No locales are added besides English, but this is the
standard industry best practice when adding messages to
an app.
"""

import json
import os
from enum import Enum


class GuiMessage(Enum):
    """All GUI messages."""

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
    EMPTY_MONITORS = 63
    LOG_PREFIX_INFO = 64
    LOG_PREFIX_OK = 65
    LOG_PREFIX_WARNING = 66
    LOG_PREFIX_ERROR = 67
    APP_TITLE = 68
    TOOLTIP_CYCLES = 69
    HINT_SEARCH_SWITCHES = 70
    HINT_SEARCH_MONITORS = 71
    BOX_SYSTEM_LOG = 72
    MSG_GUI_INITIALISED = 73
    MSG_GUI_READY = 74
    MSG_LANGUAGE_CHANGED = 75
    EDIT_OPENED = 76
    EDIT_EXIT_STATUS = 77
    RELOAD_NO_FILE_OPEN = 78
    MSG_TRACE_VIEW_RESET = 79
    MSG_SIM_BUSY = 80
    MSG_RUN_COMPLETE = 81
    MSG_RUN_STOPPED = 82
    MSG_CONTINUE_COMPLETE = 83
    MSG_CONTINUE_STOPPED = 84
    MSG_REPLAY_STOPPED = 85
    MSG_TRACE_REPLAY_BUSY = 86
    MSG_SWITCH_CHANGE_BUSY = 87
    MSG_SWITCH_SET_REFRESHED = 88
    MSG_MONITOR_CHANGE_BUSY = 89
    MSG_MONITOR_ADD_FAILED = 90
    MSG_MONITOR_ENABLED_BACKFILLED = 91
    MSG_MONITOR_REMOVE_FAILED = 92
    MSG_MONITOR_DISABLED = 93
    MSG_RELOAD_BUSY = 94
    EMPTY_SWITCHES = 95
    EMPTY_FILTERED = 96


class GuiTranslator:
    """
    Utility class for message loading.

    Initialises all the messages from the JSON
    file, loads them. The user may then change
    the language of the localisation using
    #set_language, or simply retrieve messages
    as they wish.
    """

    _MSGS_PATH: str = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "locales", "messages.json"
    )

    def __init__(self, language_code: str = "en") -> None:
        """Instantiate the translator and load all languages from messages.json."""
        try:
            with open(self._MSGS_PATH, "r", encoding="utf-8") as f:
                # load all messages from JSON file in a hashtable
                # also loads headers (like en), this is basic json
                self._all_msgs: dict[str, dict[str, str]] = json.load(f)
        except FileNotFoundError:
            print("Warning: messages.json file not found (should not happen!)")
            self._all_msgs = {}

        # group languages in a list by the hashtable keys
        # initialise messages and set the language to the chosen code
        self.available_languages: list[str] = list(self._all_msgs.keys())
        self.messages: dict[GuiMessage, str] = {}
        self.set_language(language_code)

    def set_language(self, language_code: str) -> None:
        """
        Switch to a different language.

        This method reloads all messages from the JSON
        file.
        """
        # retrieve the raw messages for the given code.
        # if not present, we default to an empty dict {}
        raw_msgs: dict[str, str] = self._all_msgs.get(language_code, {})
        if not raw_msgs:
            print(f"Warning: Language '{language_code}' not found in messages.json.")
            return

        # set the language code and reload the messages.
        self.language: str = language_code
        self.messages: dict[GuiMessage, str] = {
            GuiMessage[key]: val for key, val in raw_msgs.items()
        }

    def get(self, msg_type: GuiMessage, **msg_kwargs: object) -> str:
        """Fetch and format a string using the Enum."""
        # if the message is not present, return
        # a missing text.
        if msg_type not in self.messages:
            return f"{msg_type.name} is missing!"

        # retrieve the raw template and format it with
        # the specified args.
        text_template: str = self.messages[msg_type]
        return text_template.format(**msg_kwargs)
