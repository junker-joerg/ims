"""Private, opt-in archive of completed two-sided market calculations."""

from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3

from ims.market.runner import MAX_RESULT_BYTES
from ims.market.shock_contract import INPUT_VERSION as SHOCK_VERSION
from ims.market.shock_contract import MAX_RESULT_BYTES as SHOCK_MAX_RESULT_BYTES

SCHEMA = "ims.market-result-archive.v1"
MAX_RUNS = 16
_HEX_DIGEST = re.compile("[0-9a-f]{64}")


class ArchiveError(RuntimeError):
    """Storage is unavailable, full, unsupported, or failed integrity checks."""


@dataclass(frozen=True)
class SavedResult:
    release: str
    input_schema: str
    result_schema: str
    result_digest: str
    source: bytes
    wire: bytes

    @property
    def source_hash(self) -> str:
        return sha256(self.source).hexdigest()

    @property
    def wire_hash(self) -> str:
        return sha256(self.wire).hexdigest()

    @property
    def run_id(self) -> str:
        manifest = [SCHEMA, self.release, self.input_schema, self.result_schema,
                    self.result_digest, self.source_hash, self.wire_hash]
        return sha256(json.dumps(manifest, separators=(",", ":")).encode()).hexdigest()

    def check_shape(self) -> None:
        max_wire = SHOCK_MAX_RESULT_BYTES if self.input_schema == SHOCK_VERSION else MAX_RESULT_BYTES
        if (not all(isinstance(item, str) and item for item in
                    (self.release, self.input_schema, self.result_schema, self.result_digest))
                or not _HEX_DIGEST.fullmatch(self.result_digest)
                or not isinstance(self.source, bytes) or not isinstance(self.wire, bytes)
                or not self.source or len(self.source) > 16 * 1024**2
                or not self.wire or len(self.wire) > max_wire):
            raise ArchiveError("Ungültige Archivdaten")


def save(path: Path, entry: SavedResult) -> str:
    """Store metadata and both payloads in one SQLite commit, without partial rows."""
    entry.check_shape()
    run_id = entry.run_id
    try:
        # Keep new archives private on POSIX. The path is scoped by the caller.
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
        with closing(sqlite3.connect(path, timeout=5)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS market_runs (
                run_id TEXT PRIMARY KEY NOT NULL,
                store_schema TEXT NOT NULL, release TEXT NOT NULL,
                input_schema TEXT NOT NULL, result_schema TEXT NOT NULL,
                result_digest TEXT NOT NULL, source BLOB NOT NULL, wire BLOB NOT NULL
            )""")
            if db.execute("SELECT 1 FROM market_runs WHERE run_id = ?", (run_id,)).fetchone():
                if _load(db, run_id) != entry:
                    raise ArchiveError("Gespeicherte Daten stimmen nicht überein")
                return run_id
            if db.execute("SELECT COUNT(*) FROM market_runs").fetchone()[0] >= MAX_RUNS:
                raise ArchiveError("Privates Ergebnisarchiv voll")
            db.execute("INSERT INTO market_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
                run_id, SCHEMA, entry.release, entry.input_schema, entry.result_schema,
                entry.result_digest, entry.source, entry.wire,
            ))
    except (OSError, sqlite3.Error) as exc:
        raise ArchiveError("Privates Ergebnisarchiv nicht beschreibbar") from exc
    return run_id


def _load(db: sqlite3.Connection, run_id: str) -> SavedResult | None:
    row = db.execute(
        """SELECT store_schema, release, input_schema, result_schema, result_digest, source, wire
           FROM market_runs WHERE run_id = ?""", (run_id,),
    ).fetchone()
    if row is None:
        return None
    if row[0] != SCHEMA:
        raise ArchiveError("Nicht unterstützte Archivversion")
    entry = SavedResult(*row[1:])
    entry.check_shape()
    if entry.run_id != run_id:
        raise ArchiveError("Integritätsprüfung des Archivs fehlgeschlagen")
    return entry


def load(path: Path, run_id: str) -> SavedResult | None:
    """Open a committed result directly; missing archives are never created."""
    if not _HEX_DIGEST.fullmatch(run_id) or not path.exists():
        return None
    try:
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
            return _load(db, run_id)
    except (OSError, sqlite3.Error) as exc:
        raise ArchiveError("Privates Ergebnisarchiv nicht lesbar") from exc
