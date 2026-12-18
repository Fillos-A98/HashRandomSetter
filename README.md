# HEXORA.ultimate

<p align="center">
  <strong>Turn ordinary filenames into hexadecimal identifiers.</strong>
  <br />
  A small interactive terminal utility for Linux.
</p>

<p align="center">
  <code>v1.1.0</code> · <code>Python 3.11+</code> · <code>Linux</code> · <code>Arch Linux</code>
</p>

---

HEXORA.ultimate renames files in a selected directory to randomly generated, 16-character lowercase hexadecimal names. File extensions are preserved, directory structure stays in place, and file contents are never opened or modified.

It is built for people who want to replace descriptive filenames with compact, randomized identifiers — without writing a one-off shell script.

> [!CAUTION]
> **Renaming is permanent. There is no undo, backup, or filename history.**
>
> The `rename` command starts changing filenames immediately. Review the selected directory and recursion setting with `status` first. Test HEXORA.ultimate on a disposable directory before using it on important data.

## Contents

- [Features](#features)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Commands](#commands)
- [How filenames are generated](#how-filenames-are-generated)
- [Safety and limitations](#safety-and-limitations)
- [Development](#development)

## Features

- **Random hexadecimal names** — 16 lowercase hex characters generated with Python's cryptographically secure `secrets` module.
- **Extension preservation** — the final file extension is kept exactly as it was.
- **Interactive terminal interface** — command-driven shell with live progress and a completion summary.
- **Optional recursion** — process a directory alone or include its subdirectories.
- **Collision handling** — existing filenames are reserved and never intentionally overwritten.
- **No content modification** — HEXORA.ultimate changes directory entries, not file data.
- **Arch Linux packaging** — includes a local `PKGBUILD`.

## Installation

### Arch Linux

Clone or download this repository, then run these commands from its root directory:

```bash
sudo pacman -S --needed base-devel
makepkg -si
```

The local `PKGBUILD` builds the package from the files in the checkout, runs the test suite, and installs it through pacman. Keep the project files together when building.

Launch the application:

```bash
hexora.ultimate
```

### From source

Requirements: Linux and Python 3.11 or newer.

```bash
git clone https://github.com/Fillos-A98/HashRandomSetter.git
cd HashRandomSetter

python -m venv .venv
source .venv/bin/activate
python -m pip install -e .

hexora.ultimate
```

## Quick start

A typical session looks like this:

```text
hexora.ultimate ❯ select "~/Videos/Family trip"
hexora.ultimate ❯ ls
hexora.ultimate ❯ recursive on
hexora.ultimate ❯ status

hexora.ultimate ❯ rename
hexora.ultimate ❯ quit
```

The selected directory is the target. Recursive mode is optional and disabled by default. Run `status` before `rename` to rescan the target and check how many eligible files will be processed.

Paths can contain spaces. You can wrap them in quotes, or enter an unquoted path after `select`:

```text
hexora.ultimate ❯ select /home/me/My Videos
```

## Commands

| Command | Description |
| --- | --- |
| `help` | Show the available commands. |
| `select <path>` | Choose the directory to process. Supports relative paths, `~`, spaces, and optional surrounding quotes. |
| `ls` | Show the selected path and its immediate contents, including hidden entries. A trailing `/` marks directories and `@` marks symlinks. |
| `recursive on` | Include files in all subdirectories, including hidden directories. |
| `recursive off` | Process files in the selected directory only. This is the default. |
| `status` | Rescan and display the selected path, recursion mode, and eligible file count. |
| `rename` | Rescan, rename eligible files, show live progress, and print a summary. |
| `clear` | Clear the terminal without resetting session settings. |
| `exit`, `quit` | Leave the application. |

If a `select` operation fails, the previous target is cleared rather than retained.

With no selection, `ls` shows the directory where you started HEXORA.ultimate.
It leaves the rename target unchanged and lists one level even when recursion is on.

## How filenames are generated

Each eligible file receives a new basename made from 16 lowercase hexadecimal characters. The value is generated using:

```python
secrets.token_hex(8)
```

Examples:

| Before | Example result |
| --- | --- |
| `my_video.MP4` | `a8f3c91e2b7d4f60.MP4` |
| `recording.final.mov` | `d42b7e91c5a8306f.mov` |
| `archive.tar.gz` | `7c1e9a4b82f06d31.gz` |
| `.profile` | `870ecbea73be2df1` |
| `.photo.GIF` | `2a2527c12dc117b6.GIF` |
| `LICENSE` | `62581a07dfd826ba` |

HEXORA.ultimate follows Python's `os.path.splitext` behavior: it preserves the final extension, not every suffix in a multi-part filename. A leading dot by itself is not treated as an extension, so dotfiles such as `.profile` are renamed without one. Renaming a dotfile this way also makes it visible in ordinary directory listings.

## Safety and limitations

HEXORA.ultimate is deliberately conservative about what it processes, but the operation is still destructive to the original names.

- **Processed:** regular files inside the selected directory, subject to the selected recursion mode.
- **Skipped:** directories, symbolic links, and special files.
- **Path checks:** selected paths cannot contain symlink components.
- **File contents:** never read or written. Only filenames are changed.
- **Permissions:** the process needs permission to modify the relevant parent directories.
- **Collisions:** destinations are reserved before processing, excluding existing directory entries. Each move uses Linux `renameat2(RENAME_NOREPLACE)`; a newly encountered collision causes another random name to be generated. Existing files are not intentionally overwritten.
- **Filesystem support:** filesystems that do not support the required no-replace rename operation fail safely.
- **Concurrent changes:** keep the target directory tree idle while a rename run is in progress. HEXORA.ultimate rechecks source identity before each move, but Linux cannot combine that check and the rename into one atomic operation.
- **Interruptions:** each successful rename is permanent, including when a run is interrupted. There is no automatic rollback.
- **Errors:** progress reports successful and failed moves. Scan errors, such as inaccessible subdirectories, are reported separately; other accessible files may still be processed.

**Recommended workflow:** start with a disposable test directory, run `select`, inspect `status`, and only then run `rename`.

## Development

Create an isolated environment and install the project in editable mode:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

The tests use temporary directories. Run them as a regular user to exercise real filesystem permission behavior.

---

<p align="center">
  <sub>HEXORA.ultimate — random hexadecimal filenames, no unnecessary ceremony.</sub>
</p>
