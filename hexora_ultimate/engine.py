"""Snapshot regular files, plan disjoint names, then commit with no overwrite."""

import errno
import os
import secrets
import stat
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass, field
from pathlib import Path

from .filesystem import Directory, move


@dataclass
class File:
    name: str
    info: os.stat_result


@dataclass
class Batch:
    directory: Directory
    files: list[File] = field(default_factory=list)
    occupied: set[str] = field(default_factory=set)

    def reserve(self, source: str) -> str:
        extension = os.path.splitext(source)[1]
        for _ in range(128):
            candidate = secrets.token_hex(8) + extension
            if candidate not in self.occupied:
                self.occupied.add(candidate)
                return candidate
        raise OSError(errno.EEXIST, "Could not allocate a unique filename")


@dataclass
class Scan:
    batches: list[Batch] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(len(batch.files) for batch in self.batches)


def _issue(path: Path, error: OSError) -> str:
    return f"{str(path)!r} — {error.strerror or error}"


def scan(root: Directory, recursive: bool) -> Scan:
    """Count accessible regular files, including dotfiles, without following links."""
    result = Scan()
    pending = [root]
    while pending:
        directory = pending.pop()
        batch = Batch(directory)
        try:
            with directory.open() as fd, os.scandir(fd) as entries:
                for entry in entries:
                    batch.occupied.add(entry.name)
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError as error:
                        result.errors.append(_issue(directory.path / entry.name, error))
                        continue
                    if stat.S_ISREG(info.st_mode):
                        batch.files.append(File(entry.name, info))
                    elif recursive and stat.S_ISDIR(info.st_mode):
                        pending.append(Directory(directory.path / entry.name, info))
        except OSError as error:
            result.errors.append(_issue(directory.path, error))
        if batch.files:
            result.batches.append(batch)
    return result


@dataclass
class Result:
    renamed: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def completed(self) -> int:
        return self.renamed + self.failed


def _commit(fd: int, batch: Batch, file: File, target: str) -> None:
    for _ in range(128):
        current = os.stat(file.name, dir_fd=fd, follow_symlinks=False)
        if not stat.S_ISREG(current.st_mode) or not os.path.samestat(
            file.info, current
        ):
            raise OSError(errno.ESTALE, "Source changed since the scan")
        try:
            move(fd, file.name, target)
            return
        except FileExistsError:
            # A new entry appeared after the scan. The kernel left both intact.
            target = batch.reserve(file.name)
    raise OSError(errno.EEXIST, "Repeated destination collisions")


def rename(scan: Scan, progress: Callable[[Result], None] | None = None) -> Result:
    """Process each directory independently. No temporary files or name logs."""
    result = Result()
    for batch in scan.batches:
        # Phase 1: exclude every original entry and reserve all destinations
        # before changing this directory. No destination can be a later source.
        plan = []
        for file in batch.files:
            try:
                plan.append((file, batch.reserve(file.name)))
            except OSError as error:
                result.errors.append(_issue(batch.directory.path / file.name, error))
                result.failed += 1
                if progress:
                    progress(result)

        # Phase 2: commit each move atomically relative to the same directory.
        with ExitStack() as stack:
            try:
                fd = stack.enter_context(batch.directory.open())
            except OSError as error:
                result.errors.append(_issue(batch.directory.path, error))
                result.failed += len(plan)
                if progress:
                    progress(result)
                continue
            for file, target in plan:
                try:
                    _commit(fd, batch, file, target)
                except OSError as error:
                    result.errors.append(
                        _issue(batch.directory.path / file.name, error)
                    )
                    result.failed += 1
                else:
                    result.renamed += 1
                if progress:
                    progress(result)
    return result
