"""Linux directory access and atomic, no-replace renames."""

import ctypes
import errno
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

_RENAME_NOREPLACE = 1
_renameat2 = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
if _renameat2 is not None:
    _renameat2.argtypes = (
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    )
    _renameat2.restype = ctypes.c_int


def move(fd: int, source: str, target: str) -> None:
    """Never fall back to os.rename, which can overwrite a racing destination."""
    if _renameat2 is None:
        raise OSError(errno.ENOSYS, "This system lacks renameat2")
    if _renameat2(fd, os.fsencode(source), fd, os.fsencode(target), _RENAME_NOREPLACE):
        code = ctypes.get_errno()
        if code in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise OSError(code, "Atomic no-replace rename is unavailable")
        raise OSError(code, os.strerror(code))


@contextmanager
def _open_directory(path: Path) -> Iterator[int]:
    # O_NOFOLLOW applies only to the last component of an open, so walk each
    # component separately. O_PATH allows traversing search-only ancestors.
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags | os.O_PATH)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags | os.O_PATH, dir_fd=fd)
            os.close(fd)
            fd = child
        readable = os.open(".", flags | os.O_RDONLY, dir_fd=fd)
        try:
            yield readable
        finally:
            os.close(readable)
    except NotADirectoryError as error:
        raise NotADirectoryError(
            errno.ENOTDIR, "Expected a directory without symbolic links"
        ) from error
    finally:
        os.close(fd)


@dataclass(frozen=True)
class Directory:
    path: Path
    info: os.stat_result

    @classmethod
    def select(cls, path: Path) -> "Directory":
        path = path.expanduser().absolute()
        with _open_directory(path) as fd:
            return cls(path, os.fstat(fd))

    @contextmanager
    def open(self) -> Iterator[int]:
        with _open_directory(self.path) as fd:
            if not os.path.samestat(self.info, os.fstat(fd)):
                raise OSError(errno.ESTALE, "Directory changed since selection")
            yield fd
