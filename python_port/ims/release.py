"""Authoritative application release; independent of model/schema versions."""
from __future__ import annotations

import re

VERSION = "2.0.0-beta.1"


def windows_file_version(version: str) -> str:
    """Map supported releases to an ordered four-part Windows file version."""
    number = r"(0|[1-9][0-9]*)"
    match = re.fullmatch(rf"{number}\.{number}\.{number}(?:-(alpha|beta)\.{number})?", version)
    if match is None:
        raise ValueError("Use major.minor.patch or major.minor.patch-{alpha,beta}.number")
    parts = tuple(int(value) for value in match.groups()[:3])
    channel, counter = match.groups()[3:]
    # Preserve delivered alpha versions; give beta a separate ordered range.
    limits = {"alpha": (0, 32767), "beta": (32768, 32766)}
    if channel:
        offset, limit = limits[channel]
        if len(counter) > 5 or int(counter) > limit:
            raise ValueError("Prerelease revision exceeds its Windows range")
        revision = offset + int(counter)
    else:
        revision = 65535
    if any(value > 65535 for value in parts):
        raise ValueError("Windows version components must be between 0 and 65535")
    return ".".join(str(value) for value in (*parts, revision))


WINDOWS_FILE_VERSION = windows_file_version(VERSION)
