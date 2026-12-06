"""One-process ngspice bridge for Linux/macOS/Windows shared libraries.

Use the ordinary ngspice binary when installed. Subprocess isolation prevents
the shared engine's global circuit/plot state from leaking between decks.
"""
import argparse
import ctypes
from ctypes.util import find_library
import os


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("source", "version"))
    parser.add_argument("deck", nargs="?", default="deck.cir")
    args = parser.parse_args()
    path = os.environ.get("OTA_NGSPICE_LIBRARY") or find_library("ngspice")
    if not path:
        parser.error("Install ngspice, or point OTA_NGSPICE_LIBRARY at its shared library.")
    engine = ctypes.CDLL(path)
    display_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
    exit_type = ctypes.CFUNCTYPE(
        ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p
    )
    exit_status = []

    @display_type
    def display(message, _ident, _user):
        print(message.decode("utf-8", errors="replace"), flush=True)
        return 0

    @exit_type
    def on_exit(status, _immediate, _quit, _ident, _user):
        exit_status.append(status)
        return 0

    engine.ngSpice_Init.argtypes = [
        display_type, display_type, exit_type, ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    ]
    engine.ngSpice_Init.restype = ctypes.c_int
    engine.ngSpice_Command.argtypes = [ctypes.c_char_p]
    engine.ngSpice_Command.restype = ctypes.c_int
    if engine.ngSpice_Init(display, display, on_exit, None, None, None, None):
        return 2
    command = "source " + args.deck if args.command == "source" else "version"
    result = engine.ngSpice_Command(command.encode("utf-8"))
    # An in-deck "quit" returns from source with a nonzero command result
    # even when the controlled exit status is zero. The caller checks logs
    # and every required vector before treating a completed deck as valid.
    return next((status for status in exit_status if status), 0) if exit_status else result


if __name__ == "__main__":
    raise SystemExit(main())
