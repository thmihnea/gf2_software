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

    ABOUT_TEXT = 1
    EDIT_NO_FILE = 2
    RELOAD_MISSING = 3
    RELOAD_UP_TO_DATE = 4
    NO_ACTIVE_SIM = 5
    INVALID_NAME = 6

    MENU_FILE = 7
    MENU_ABOUT = 8
    MENU_EDIT = 9
    MENU_RELOAD = 10
    MENU_EXIT = 11
    MENU_RESET_VIEW = 12

    BOX_SIMULATION = 13
    LABEL_CYCLES = 14
    BTN_RUN = 15
    BTN_CONTINUE = 16

    BOX_SWITCHES = 17
    LABEL_ACTIVE_SWITCHES = 18
    STATE_ON = 19
    STATE_OFF = 20

    BOX_MONITORS = 21
    LABEL_ACTIVE_MONITORS = 22

    MSG_RELOAD_SUCCESS_BOX = 23
    MSG_RELOAD_ERROR_BOX = 24

    EDIT_FILE_MISSING = 25
    EDIT_NO_COMMAND = 26
    EDIT_PERMISSION_DENIED = 27
    EDIT_OS_ERROR = 28
    EDIT_UNKNOWN_ERROR = 29
    EDIT_OPENED = 30
    EDIT_EXIT_STATUS = 31

    LABEL_LANGUAGE = 32
    EMPTY_MONITORS = 33
    EMPTY_SWITCHES = 34
    EMPTY_FILTERED = 35

    LOG_PREFIX_INFO = 36
    LOG_PREFIX_OK = 37
    LOG_PREFIX_WARNING = 38
    LOG_PREFIX_ERROR = 39

    APP_TITLE = 40
    TOOLTIP_CYCLES = 41
    HINT_SEARCH_SWITCHES = 42
    HINT_SEARCH_MONITORS = 43
    BOX_SYSTEM_LOG = 44

    MSG_GUI_INITIALISED = 45
    MSG_GUI_READY = 46
    MSG_LANGUAGE_CHANGED = 47
    RELOAD_NO_FILE_OPEN = 48
    MSG_TRACE_VIEW_RESET = 49
    MSG_SIM_BUSY = 50
    MSG_RUN_COMPLETE = 51
    MSG_RUN_STOPPED = 52
    MSG_CONTINUE_COMPLETE = 53
    MSG_CONTINUE_STOPPED = 54
    MSG_SWITCH_CHANGE_BUSY = 55
    MSG_SWITCH_SET_REFRESHED = 56
    MSG_MONITOR_CHANGE_BUSY = 57
    MSG_MONITOR_ADD_FAILED = 58
    MSG_MONITOR_ENABLED_BACKFILLED = 59
    MSG_MONITOR_REMOVE_FAILED = 60
    MSG_MONITOR_DISABLED = 61
    MSG_RELOAD_BUSY = 62

    BTN_STOP = 63
    MSG_SIM_STOPPED = 64
    AUTO_SCROLL = 65
    MENU_HELP = 66
    MENU_VIEW = 67

    BTN_VIEW_3D = 68
    BTN_VIEW_2D = 69
    TOOLTIP_VIEW_MODE = 70
    MSG_VIEW_SWITCHED_3D = 71
    MSG_VIEW_SWITCHED_2D = 72
    MSG_3D_INIT_FAILED = 73
    HELP_3D_CONTROLS = 74

    PAUSE_3D_TITLE = 75
    PAUSE_3D_HINT = 76

    CURSOR_A_LABEL = 77
    CURSOR_B_LABEL = 78
    CURSOR_DELTA_LABEL = 79
    TOOLTIP_CYCLE = 80
    TOOLTIP_VALUE = 81

    LANG_ENGLISH = 82
    LANG_GREEK = 83
    MSG_INVALID_LANGUAGE = 84

    MSG_RELOAD_FAILED_TOAST = 85

    BTN_VIEW_CIRCUIT = 86
    BTN_VIEW_WAVES = 87
    TOOLTIP_VIEW_CIRCUIT = 88
    MSG_VIEW_SWITCHED_CIRCUIT = 89
    MSG_VIEW_SWITCHED_WAVES = 90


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
            with open(self._MSGS_PATH, encoding="utf-8") as f:
                # load all messages from JSON file in a hashtable
                # also loads headers (like en), this is basic json
                self._all_msgs: dict[str, dict[str, str]] = json.load(f)
        except FileNotFoundError:
            print("Warning: messages.json file not found (should not happen!)")
            self._all_msgs = {}

        # group languages in a list by the hashtable keys
        # initialise messages and set the language to the chosen code
        self.available_languages: list[str] = list(self._all_msgs.keys())
        self.language: str = language_code  # pyright: ignore[reportRedeclaration]
        self.messages: dict[GuiMessage, str] = {}  # pyright: ignore[reportRedeclaration]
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

    def has_language(self, language_code: str) -> bool:
        """Return True if the language code is available."""
        return language_code in self._all_msgs
