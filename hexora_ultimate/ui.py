"""Rich terminal views for HEXORA.ultimate."""

from collections.abc import Iterable
from os import DirEntry
from time import monotonic

from rich.columns import Columns
from rich.console import Console, Group
from rich.live import Live
from rich.padding import Padding
from rich.progress_bar import ProgressBar
from rich.table import Table
from rich.text import Text

from . import APP_NAME, __version__
from .engine import Result, Scan, rename

LOGO = (
    r"""
    __  __  ______  _  __  ____    ____    ___
   / / / / / ____/ | |/ / / __ \  / __ \  /   |
  / /_/ / / __/    |   / / / / / / /_/ / / /| |
 / __  / / /___   /   | / /_/ / / _, _/ / ___ |
/_/ /_/ /_____/  /_/|_| \____/ /_/ |_| /_/  |_|
""".strip("\n")
    + ".ultimate"
)

COMMANDS = [
    ("select <path>", "Choose a directory. Quotes are optional."),
    ("ls", "Show the current path and list its contents."),
    ("recursive on", "Include all subdirectories."),
    ("recursive off", "Process only this directory (default)."),
    ("status", "Show directory, mode and file count."),
    ("rename", "Permanently rename files immediately."),
    ("clear", "Clear the terminal."),
    ("help", "Show these commands."),
    ("exit / quit", f"Leave {APP_NAME}."),
]


def banner(console: Console) -> None:
    console.print()
    if console.width >= 58:
        colors = ("#93f5de", "#65e6da", "#44cfd8", "#4fb9e5", "#6599ef")
        for line, color in zip(LOGO.splitlines(), colors, strict=True):
            console.print(Text("  " + line, style=f"bold {color}"))
    else:
        console.print(f"  [bold cyan]{APP_NAME}[/]  [dim]v{__version__}[/]")
        console.print("  Random hexadecimal filenames")
        console.print("  [cyan]help[/] for commands")
        console.print("  [yellow]Renaming is permanent.[/]\n")
        return
    console.print(
        f"\n  [bold cyan]{APP_NAME}[/]  [dim]v{__version__}[/]\n  Random hexadecimal filenames"
    )
    console.print(
        "  Type [bold cyan]help[/] for commands. [yellow]Renaming is permanent.[/]\n"
    )


def heading(console: Console, name: str) -> None:
    console.print(f"\n  [bold cyan]{APP_NAME}[/] [dim]//[/] [bold]{name}[/]")


def details(console: Console, rows: Iterable[tuple[str, str]]) -> None:
    table = Table.grid(padding=(0, 3))
    table.add_column(style="bold cyan")
    table.add_column()
    for label, value in rows:
        table.add_row(Text("  " + label), Text(value))
    console.print(table)
    console.print()


def listing(console: Console, path: str, entries: Iterable[DirEntry[str]]) -> None:
    items = []
    for entry in sorted(entries, key=lambda item: item.name.casefold()):
        name = repr(entry.name)[1:-1]
        if entry.is_symlink():
            items.append(Text(name + "@", style="magenta"))
        elif entry.is_dir(follow_symlinks=False):
            items.append(Text(name + "/", style="bold cyan"))
        else:
            items.append(Text(name))

    console.print(Text.assemble(("  Directory   ", "bold cyan"), path))
    if items:
        console.print(Padding(Columns(items, padding=(0, 2)), (0, 0, 0, 2)))
    else:
        console.print("  [dim]Empty directory[/]")
    console.print()


def error(console: Console, message: str) -> None:
    console.print(Text.assemble(("  !  ", "bold red"), message))


def issues(console: Console, errors: list[str]) -> None:
    for message in errors[:5]:
        error(console, message)
    if len(errors) > 5:
        console.print(f"  [dim]… and {len(errors) - 5:,} more errors[/]")


def _frame(result: Result, total: int) -> Group:
    line = Table.grid(expand=True)
    line.add_column(width=2)
    line.add_column(ratio=1)
    line.add_column(width=6, justify="right")
    line.add_row(
        "",
        ProgressBar(
            total=total,
            completed=result.completed,
            style="bright_black",
            complete_style="cyan",
            finished_style="bright_cyan",
        ),
        f"[bold]{result.completed * 100 // total}%[/]",
    )
    counts = f"  {result.completed:,} / {total:,}"
    return Group(
        line,
        Text.assemble(
            counts + "  ",
            (f"{result.renamed:,} renamed", "green"),
            (f"  {result.failed:,} failed", "red" if result.failed else "dim"),
        ),
    )


def run_rename(console: Console, snapshot: Scan) -> None:
    total = snapshot.total
    if not total:
        console.print("  No eligible files found.")
        issues(console, snapshot.errors)
        return

    heading(console, "RENAMING")
    with Live(_frame(Result(), total), console=console, auto_refresh=False) as live:
        next_frame = 0.0

        def update(result: Result) -> None:
            nonlocal next_frame
            now = monotonic()
            if now >= next_frame or result.completed == total:
                live.update(_frame(result, total), refresh=True)
                next_frame = now + 0.08

        result = rename(snapshot, update)

    heading(console, "SUMMARY")
    details(
        console,
        [
            ("Renamed", f"{result.renamed:,}"),
            ("Failed", f"{result.failed:,}"),
            ("Scan errors", f"{len(snapshot.errors):,}"),
        ],
    )
    issues(console, snapshot.errors)
    issues(console, result.errors)
