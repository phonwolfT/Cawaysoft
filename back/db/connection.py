import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional, Union

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "cawaysoft.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS companies (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS lots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id  INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    codigo      TEXT    NOT NULL COLLATE NOCASE,
    pedido      TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')),
    UNIQUE(company_id, codigo)
);

CREATE TABLE IF NOT EXISTS garments (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo                  TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    lot_id                  INTEGER NOT NULL REFERENCES lots(id) ON DELETE CASCADE,
    genero                  TEXT    NOT NULL,
    talla                   TEXT    NOT NULL,
    huecos                  INTEGER NOT NULL DEFAULT 0,
    corridos                INTEGER NOT NULL DEFAULT 0,
    estado                  TEXT    NOT NULL CHECK (estado IN ('Aprobada', 'Revisión', 'Rechazada')),
    color_estado            TEXT    NOT NULL DEFAULT '#111111',
    fecha_iso               TEXT    NOT NULL,
    fecha_display           TEXT    NOT NULL,
    img_frontal_orig        TEXT    NOT NULL DEFAULT '',
    img_posterior_orig      TEXT    NOT NULL DEFAULT '',
    img_frontal_defects     TEXT    NOT NULL DEFAULT '',
    img_posterior_defects   TEXT    NOT NULL DEFAULT '',
    img_frontal_measures    TEXT    NOT NULL DEFAULT '',
    img_posterior_measures  TEXT    NOT NULL DEFAULT '',
    pdf_path                TEXT    NOT NULL DEFAULT '',
    qr_serial               TEXT    NOT NULL DEFAULT '',
    qr_url                  TEXT    NOT NULL DEFAULT '',
    qr_path                 TEXT    NOT NULL DEFAULT '',
    qr_image                BLOB,
    patrones_json           TEXT    NOT NULL DEFAULT '[]',
    colores_json            TEXT    NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS garment_measures (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    garment_id  INTEGER NOT NULL REFERENCES garments(id) ON DELETE CASCADE,
    orden       INTEGER NOT NULL DEFAULT 0,
    parametro   TEXT    NOT NULL,
    frontal     REAL    NOT NULL DEFAULT 0.0,
    posterior   REAL    NOT NULL DEFAULT 0.0,
    promedio    REAL    NOT NULL DEFAULT 0.0,
    referencia  REAL,
    tolerancia  REAL,
    diferencia  REAL,
    aprobado    INTEGER NOT NULL DEFAULT 1,
    UNIQUE(garment_id, parametro)
);

-- Índices compuestos para filtrado y paginación O(log N)
CREATE INDEX IF NOT EXISTS idx_lots_company_created
    ON lots(company_id, id DESC);

CREATE INDEX IF NOT EXISTS idx_garments_lot_estado_id
    ON garments(lot_id, estado, id DESC);

CREATE INDEX IF NOT EXISTS idx_garments_lot_codigo
    ON garments(lot_id, codigo);

CREATE INDEX IF NOT EXISTS idx_measures_garment_orden
    ON garment_measures(garment_id, orden);
"""


class DatabaseConnection:
    """Gestor de conexiones SQLite con WAL, Foreign Keys e índices optimizados."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None):
        if db_path is None:
            self.db_path: Union[str, Path] = DEFAULT_DB_PATH
        elif str(db_path) == ":memory:":
            self.db_path = ":memory:"
        else:
            self.db_path = Path(db_path).resolve()
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._persistent_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._persistent_conn = self._create_connection()

        self.initialize_schema()

    def _create_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if self.db_path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -16000;")  # ~16 MB cache en RAM
        return conn

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        """Proporciona una transacción atómica (commit automático o rollback en excepción)."""
        conn = self._persistent_conn if self._persistent_conn is not None else self._create_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            if self._persistent_conn is None:
                conn.close()

    def initialize_schema(self) -> None:
        with self.session() as conn:
            conn.executescript(SCHEMA_SQL)
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(garments);").fetchall()}
            migrations = [
                ("qr_serial", "TEXT NOT NULL DEFAULT ''"),
                ("qr_url", "TEXT NOT NULL DEFAULT ''"),
                ("qr_path", "TEXT NOT NULL DEFAULT ''"),
                ("qr_image", "BLOB"),
            ]
            for col_name, col_def in migrations:
                if col_name not in cols:
                    conn.execute(f"ALTER TABLE garments ADD COLUMN {col_name} {col_def};")

    def close(self) -> None:
        if self._persistent_conn is not None:
            self._persistent_conn.close()
            self._persistent_conn = None
