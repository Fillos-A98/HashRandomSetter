"""Interactive command loop. All selection and history stay in memory."""

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.formatted_text import HTML
from rich.console import Console

from . import APP_NAME, ui
from .engine import scan
from .filesystem import Directory


def _path(argument: str) -> Path:
    if argument.startswith(("'", '"')):
        if len(argument) < 2 or argument[-1] != argument[0]:
            raise ValueError("Close the quote around the directory path.")
        argument = argument[1:-1]
    if not argument:
        raise ValueError("Usage: select <path>")
    return Path(argument)


def _display(directory: Directory) -> str:
    # Quote control characters in paths before printing them to the terminal.
    return repr(str(directory.path))[1:-1]


@dataclass
class Shell:
    console: Console
    directory: Directory | None = None
    recursive: bool = False

    def execute(self, line: str) -> bool:
        """Return False when the session should end."""
        parts = line.strip().split(maxsplit=1)
        if not parts:
            return True
        command = parts[0]
        argument = parts[1] if len(parts) > 1 else ""
        try:
            if command == "select":
                self.select(argument)
            elif command == "recursive":
                if argument not in ("on", "off"):
                    raise ValueError("Usage: recursive on | recursive off")
                self.recursive = argument == "on"
                ui.details(self.console, [("Recursive", argument)])
            elif argument:
                raise ValueError("Unexpected arguments. Type help for usage.")
            elif command == "help":
                ui.heading(self.console, "COMMANDS")
                ui.details(self.console, ui.COMMANDS)
            elif command == "status":
                self.status()
            elif command == "ls":
                self.list_directory()
            elif command == "rename":
                if self.directory is None:
                    raise ValueError("Choose a directory first with select <path>.")
                ui.run_rename(self.console, scan(self.directory, self.recursive))
            elif command == "clear":
                self.console.clear()
            elif command in ("exit", "quit"):
                return False
            else:
                raise ValueError("Unknown command. Type help for available commands.")
        except ValueError as error:
            ui.error(self.console, str(error))
        return True

    def select(self, argument: str) -> None:
        # A failed selection must not leave the previous target armed.
        self.directory = None
        try:
            self.directory = Directory.select(_path(argument))
        except OSError as error:
            ui.error(
                self.console, f"Cannot select {argument!r} — {error.strerror or error}"
            )
        except RuntimeError as error:  # Path.expanduser could not find the home.
            ui.error(self.console, str(error))
        else:
            ui.details(self.console, [("Selected", _display(self.directory))])

    def list_directory(self) -> None:
        try:
            # Browsing the working directory must never select it for rename.
            directory = self.directory or Directory.select(Path.cwd())
            with directory.open() as fd, os.scandir(fd) as entries:
                ui.listing(self.console, _display(directory), entries)
        except OSError as error:
            ui.error(self.console, f"Cannot list directory — {error.strerror or error}")

    def status(self) -> None:
        snapshot = scan(self.directory, self.recursive) if self.directory else None
        ui.heading(self.console, "STATUS")
        ui.details(
            self.console,
            [
                (
                    "Directory",
                    _display(self.directory) if self.directory else "Not selected",
                ),
                ("Recursive", "on" if self.recursive else "off"),
                ("Files", f"{snapshot.total:,}" if snapshot else "—"),
            ],
        )
        if snapshot:
            ui.issues(self.console, snapshot.errors)


def main() -> None:
    console = Console(highlight=False)
    shell = Shell(console)
    ui.banner(console)
    session = PromptSession() if sys.stdin.isatty() and console.is_terminal else None
    prompt = HTML(
        f"<b><ansicyan>{APP_NAME.lower()}</ansicyan></b> "
        "<ansibrightblack>\u276f</ansibrightblack> "
    )
    while True:
        try:
            line = session.prompt(prompt) if session else input()
        except EOFError:
            break
        except KeyboardInterrupt:
            continue
        try:
            if not shell.execute(line):
                break
        except KeyboardInterrupt:
            console.print(
                "\n  [yellow]Interrupted. Completed renames are permanent.[/]"
            )
