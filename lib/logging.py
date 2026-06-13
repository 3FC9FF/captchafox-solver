from datetime import datetime
from colorist import ColorHex as h
from colorama import Fore
from enum import IntEnum


C = {
    "green": h("#1ff389"),
    "red": h("#f55656"),
    "yellow": h("#FFCD00"),
    "magenta": h("#b207f5"),
    "blue": h("#32b4f5"),
    "cyan": h("#aaffff"),
    "gray": h("#607D8B"),
    "white": h("#DCDCDC"),
    "pink": "\033[38;5;176m",
    "light_blue": h("#07f0ec"),
    "aqua": h("#3FC9FF"),
    "purple": h("#F04BD4"),
    "neongreen": h("#33ff9c"),
    "orange": h("#FFA500"),
}
reset = Fore.RESET


class Levels(IntEnum):
    INFO = 1
    SUCCESS = 2
    FAILED = 3
    DEBUG = 4
    SOLVED = 5
    CHALLENGE = 6
    ERROR = 7


LEVEL_TAGS = {
    Levels.INFO: ("\033[34m", "INFO"),
    Levels.SUCCESS: (C["orange"], "Success"),
    Levels.FAILED: (f"\033[1m" + Fore.RED, "Failed"),
    Levels.ERROR: (f"\033[1m" + Fore.RED, "ERROR"),
    Levels.DEBUG: ("\033[33m", "DEBUG"),
    Levels.SOLVED: ("\033[32m", "Solved"),
    Levels.CHALLENGE: (C["blue"], "CHALLENGE")
}


def printf(level: Levels, msg=None, args=None):
    args = args or {}
    msg = "" if msg is None else str(msg)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out = " ".join(
        f"{C['gray']}{name}={Fore.RESET}{C['purple']}{item}{Fore.RESET}"
        for name, item in args.items()
    )

    level_color, level_label = LEVEL_TAGS.get(level, ("", ""))
    tag = (
        f"{level_color}{level_label:<11}{Fore.RESET} |"
        if level_label
        else ""
    )

    print(" ".join(filter(None, [
        f"{C['gray']}{Fore.RESET}{C['purple']}{now}{Fore.RESET}{C['gray']}{Fore.RESET} |",
        tag,
        msg,
        out,
    ])))
