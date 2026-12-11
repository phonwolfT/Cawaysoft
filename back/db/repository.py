import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .connection import DatabaseConnection
from .models import CompanySummary, GarmentRecord, LotSummary, MeasureRecord, PageResult
from .storage import resolve_media_path, to_relative_media_path

_MESES_ES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")

VALID_ESTADOS = ("Aprobada", "Revisión", "Rechazada")

# Columnas de garments sin el BLOB qr_image (evita cargar binarios en listados paginados)
_GARMENT_LIST_COLS = """
    g.id, g.codigo, g.lot_id, g.genero, g.talla, g.huecos, g.corridos,
    g.estado, g.color_estado, g.fecha_iso, g.fecha_display,
    g.img_frontal_orig, g.img_posterior_orig,
    g.img_frontal_defects, g.img_posterior_defects,
    g.img_frontal_measures, g.img_posterior_measures,
    g.pdf_path, g.qr_serial, g.qr_url, g.qr_path,
    g.patrones_json, g.colores_json
"""


def format_date_es(dt: Optional[datetime] = None) -> Tuple[str, str]:
    """Devuelve (fecha_iso, fecha_display_es) p.ej. ('2026-11-27 15:35:00', '27 nov 2026, 15:35')."""
    now = dt or datetime.now()
    iso = now.strftime("%Y-%m-%d %H:%M:%S")
    disp = f"{now.day:02d} {_MESES_ES[now.month - 1]} {now.year}, {now.strftime('%H:%M')}"
    return iso, disp


def normalize_estado(raw_status: str) -> str:
    """Convierte 'APROBADO'/'Aprobada'/'RECHAZADO'/'REVISIÓN' al estándar ('Aprobada', 'Revisión', 'Rechazada')."""
    u = (raw_status or "").strip().upper()
    if "APROB" in u:
        return "Aprobada"
    if "RECHAZ" in u:
        return "Rechazada"
    return "Revisión"


class QualityRepository:
    """Repositorio profesional SQLite con consultas agregadas y filtrado paginado O(log N)."""

    def __init__(self, db: Optional[DatabaseConnection] = None):
        self.db = db or DatabaseConnection()

    # =========================================================================
    # 1. EMPRESAS / UNIDADES PRODUCTIVAS
    # =========================================================================
    def list_companies(self, search: str = "") -> List[CompanySummary]:
        """Devuelve todas las empresas con sus conteos de lotes y prendas calculados en una sola consulta SQL."""
        q = (search or "").strip()
        where_sql = "WHERE c.nombre LIKE ? ESCAPE '\\'" if q else ""
        params: Tuple[Any, ...] = (f"%{self._escape_like(q)}%",) if q else ()

        sql = f"""
            SELECT
                c.id                                                          AS id,
                c.nombre                                                      AS nombre,
                COUNT(DISTINCT l.id)                                          AS lotes,
                COUNT(g.id)                                                   AS prendas,
                COALESCE(SUM(CASE WHEN g.estado = 'Aprobada'  THEN 1 ELSE 0 END), 0) AS aprobadas,
                COALESCE(SUM(CASE WHEN g.estado = 'Revisión'  THEN 1 ELSE 0 END), 0) AS revision,
                COALESCE(SUM(CASE WHEN g.estado = 'Rechazada' THEN 1 ELSE 0 END), 0) AS rechazadas
            FROM companies c
            LEFT JOIN lots l     ON l.company_id = c.id
            LEFT JOIN garments g ON g.lot_id = l.id
            {where_sql}
            GROUP BY c.id, c.nombre
            ORDER BY c.id ASC;
        """
        with self.db.session() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            CompanySummary(
                id=r["id"],
                nombre=r["nombre"],
                lotes=r["lotes"],
                prendas=r["prendas"],
                aprobadas=r["aprobadas"],
                revision=r["revision"],
                rechazadas=r["rechazadas"],
            )
            for r in rows
        ]

    def get_company_summary(self, nombre: str) -> Optional[CompanySummary]:
        sql = """
            SELECT
                c.id                                                          AS id,
                c.nombre                                                      AS nombre,
                COUNT(DISTINCT l.id)                                          AS lotes,
                COUNT(g.id)                                                   AS prendas,
                COALESCE(SUM(CASE WHEN g.estado = 'Aprobada'  THEN 1 ELSE 0 END), 0) AS aprobadas,
                COALESCE(SUM(CASE WHEN g.estado = 'Revisión'  THEN 1 ELSE 0 END), 0) AS revision,
                COALESCE(SUM(CASE WHEN g.estado = 'Rechazada' THEN 1 ELSE 0 END), 0) AS rechazadas
            FROM companies c
            LEFT JOIN lots l     ON l.company_id = c.id
            LEFT JOIN garments g ON g.lot_id = l.id
            WHERE c.nombre = ?
            GROUP BY c.id, c.nombre;
        """
        with self.db.session() as conn:
            r = conn.execute(sql, (nombre.strip(),)).fetchone()
        if not r:
            return None
        return CompanySummary(
            id=r["id"],
            nombre=r["nombre"],
            lotes=r["lotes"],
            prendas=r["prendas"],
            aprobadas=r["aprobadas"],
            revision=r["revision"],
            rechazadas=r["rechazadas"],
        )

    def create_company(self, nombre: str) -> CompanySummary:
        clean = nombre.strip()
        if not clean:
            raise ValueError("El nombre de la empresa no puede estar vacío.")
        with self.db.session() as conn:
            cur = conn.execute("INSERT INTO companies (nombre) VALUES (?);", (clean,))
            cid = int(cur.lastrowid)
        return CompanySummary(id=cid, nombre=clean, lotes=0, prendas=0, aprobadas=0, revision=0, rechazadas=0)

    def rename_company(self, old_name: str, new_name: str) -> bool:
        clean_old = old_name.strip()
        clean_new = new_name.strip()
        if not clean_new:
            raise ValueError("El nuevo nombre de la empresa no puede estar vacío.")
        with self.db.session() as conn:
            cur = conn.execute("UPDATE companies SET nombre = ? WHERE nombre = ?;", (clean_new, clean_old))
            return cur.rowcount > 0

    def delete_company(self, nombre: str) -> bool:
        with self.db.session() as conn:
            cur = conn.execute("DELETE FROM companies WHERE nombre = ?;", (nombre.strip(),))
            return cur.rowcount > 0

    def clear_all_data(self) -> None:
        """Elimina todos los registros de empresas, lotes, prendas y medidas, reiniciando los contadores."""
        with self.db.session() as conn:
            conn.execute("DELETE FROM garment_measures;")
            conn.execute("DELETE FROM garments;")
            conn.execute("DELETE FROM lots;")
            conn.execute("DELETE FROM companies;")
            conn.execute("DELETE FROM sqlite_sequence;")

    # =========================================================================
    # 2. LOTES POR EMPRESA
    # =========================================================================
    def next_lot_defaults(self, company_name: str, dt: Optional[datetime] = None) -> Tuple[str, str]:
        """Calcula automáticamente el siguiente código de lote ('Lote XX') para la empresa y la fecha actual."""
        import re
        now = dt or datetime.now()
        fecha_hoy = f"{now.day:02d} {_MESES_ES[now.month - 1]} {now.year}"
        c_name = (company_name or "").strip()
        if not c_name:
            return "Lote 01", fecha_hoy

        sql = """
            SELECT l.codigo
            FROM lots l
            INNER JOIN companies c ON c.id = l.company_id
            WHERE c.nombre = ?;
        """
        max_num = 0
        with self.db.session() as conn:
            rows = conn.execute(sql, (c_name,)).fetchall()
            for r in rows:
                nums = re.findall(r"\d+", r["codigo"] or "")
                if nums:
                    max_num = max(max_num, int(nums[-1]))
                else:
                    max_num += 1
        return f"Lote {max_num + 1:02d}", fecha_hoy

    def ensure_lot(self, company_name: str, lot_code: str, pedido: str = "") -> int:
        """Garantiza que la empresa y el lote existan y devuelve lot_id."""
        c_name = company_name.strip()
        l_code = lot_code.strip()
        p_code = pedido.strip()
        if not c_name or not l_code:
            raise ValueError("Empresa y código de lote son obligatorios.")

        with self.db.session() as conn:
            conn.execute("INSERT OR IGNORE INTO companies (nombre) VALUES (?);", (c_name,))
            c_row = conn.execute("SELECT id FROM companies WHERE nombre = ?;", (c_name,)).fetchone()
            company_id = int(c_row["id"])

            conn.execute(
                "INSERT OR IGNORE INTO lots (company_id, codigo, pedido) VALUES (?, ?, ?);",
                (company_id, l_code, p_code),
            )
            if p_code:
                conn.execute(
                    "UPDATE lots SET pedido = ? WHERE company_id = ? AND codigo = ? AND (pedido = '' OR pedido IS NULL);",
                    (p_code, company_id, l_code),
                )
            l_row = conn.execute(
                "SELECT id FROM lots WHERE company_id = ? AND codigo = ?;",
                (company_id, l_code),
            ).fetchone()
            return int(l_row["id"])

    def list_lots(self, company_name: str, search: str = "") -> List[LotSummary]:
        """Lista los lotes de una empresa con sus totales agregados en SQL."""
        q = (search or "").strip()
        extra_filter = "AND (l.codigo LIKE ? ESCAPE '\\' OR l.pedido LIKE ? ESCAPE '\\')" if q else ""
        params: List[Any] = [company_name.strip()]
        if q:
            like = f"%{self._escape_like(q)}%"
            params.extend([like, like])

        sql = f"""
            SELECT
                l.id                                                          AS id,
                c.id                                                          AS company_id,
                c.nombre                                                      AS company_name,
                l.codigo                                                      AS codigo,
                l.pedido                                                      AS pedido,
                COUNT(g.id)                                                   AS prendas,
                COALESCE(SUM(CASE WHEN g.estado = 'Aprobada'  THEN 1 ELSE 0 END), 0) AS aprobadas,
                COALESCE(SUM(CASE WHEN g.estado = 'Revisión'  THEN 1 ELSE 0 END), 0) AS revision,
                COALESCE(SUM(CASE WHEN g.estado = 'Rechazada' THEN 1 ELSE 0 END), 0) AS rechazadas
            FROM lots l
            INNER JOIN companies c ON c.id = l.company_id
            LEFT JOIN garments g   ON g.lot_id = l.id
            WHERE c.nombre = ?
            {extra_filter}
            GROUP BY l.id, c.id, c.nombre, l.codigo, l.pedido
            ORDER BY l.codigo DESC, l.id DESC;
        """
        with self.db.session() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            LotSummary(
                id=r["id"],
                company_id=r["company_id"],
                company_name=r["company_name"],
                codigo=r["codigo"],
                pedido=r["pedido"],
                prendas=r["prendas"],
                aprobadas=r["aprobadas"],
                revision=r["revision"],
                rechazadas=r["rechazadas"],
            )
            for r in rows
        ]

    def get_lot_summary(self, company_name: str, lot_code: str) -> Optional[LotSummary]:
        sql = """
            SELECT
                l.id                                                          AS id,
                c.id                                                          AS company_id,
                c.nombre                                                      AS company_name,
                l.codigo                                                      AS codigo,
                l.pedido                                                      AS pedido,
                COUNT(g.id)                                                   AS prendas,
                COALESCE(SUM(CASE WHEN g.estado = 'Aprobada'  THEN 1 ELSE 0 END), 0) AS aprobadas,
                COALESCE(SUM(CASE WHEN g.estado = 'Revisión'  THEN 1 ELSE 0 END), 0) AS revision,
                COALESCE(SUM(CASE WHEN g.estado = 'Rechazada' THEN 1 ELSE 0 END), 0) AS rechazadas
            FROM lots l
            INNER JOIN companies c ON c.id = l.company_id
            LEFT JOIN garments g   ON g.lot_id = l.id
            WHERE c.nombre = ? AND l.codigo = ?
            GROUP BY l.id, c.id, c.nombre, l.codigo, l.pedido;
        """
        with self.db.session() as conn:
            r = conn.execute(sql, (company_name.strip(), lot_code.strip())).fetchone()
        if not r:
            return None
        return LotSummary(
            id=r["id"],
            company_id=r["company_id"],
            company_name=r["company_name"],
            codigo=r["codigo"],
            pedido=r["pedido"],
            prendas=r["prendas"],
            aprobadas=r["aprobadas"],
            revision=r["revision"],
            rechazadas=r["rechazadas"],
        )

    # =========================================================================
    # 3. PRENDAS: FILTRADO OPTIMIZADO, PAGINACIÓN Y REGISTRO DE INSPECCIÓN
    # =========================================================================
    def next_garment_code(self) -> str:
        """Calcula el siguiente código correlativo P-XXXX de forma segura."""
        with self.db.session() as conn:
            row = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM garments;").fetchone()
            nxt = int(row["next_id"])
            while True:
                candidate = f"P-{nxt:04d}"
                exists = conn.execute("SELECT 1 FROM garments WHERE codigo = ?;", (candidate,)).fetchone()
                if not exists:
                    return candidate
                nxt += 1

    def query_garments(
        self,
        company_name: str,
        lot_code: str,
        estado: Optional[str] = None,
        search: str = "",
        genero: Optional[str] = None,
        talla: Optional[str] = None,
        page: int = 0,
        page_size: int = 6,
    ) -> PageResult[GarmentRecord]:
        """Consulta paginada y filtrada directamente en SQLite usando índices compuestos.

        - Filtra por empresa y lote (obligatorios).
        - Filtra opcionalmente por `estado` ('Aprobada', 'Revisión', 'Rechazada'; 'Todas' o None = sin filtro).
        - Filtra por `search` (coincidencia en código de prenda, código de lote, género o talla).
        - Paginación con LIMIT y OFFSET sin cargar toda la tabla en memoria.
        """
        clauses = ["c.nombre = ?", "l.codigo = ?"]
        params: List[Any] = [company_name.strip(), lot_code.strip()]

        if estado and estado != "Todas":
            clauses.append("g.estado = ?")
            params.append(estado)

        if genero:
            clauses.append("g.genero = ?")
            params.append(genero)

        if talla:
            clauses.append("g.talla = ?")
            params.append(talla)

        q = (search or "").strip()
        if q:
            like = f"%{self._escape_like(q)}%"
            clauses.append(
                "(g.codigo LIKE ? ESCAPE '\\' OR l.codigo LIKE ? ESCAPE '\\' "
                "OR g.genero LIKE ? ESCAPE '\\' OR g.talla LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like])

        where_sql = " AND ".join(clauses)
        safe_page_size = max(1, int(page_size))

        count_sql = f"""
            SELECT COUNT(*) AS total
            FROM garments g
            INNER JOIN lots l      ON l.id = g.lot_id
            INNER JOIN companies c ON c.id = l.company_id
            WHERE {where_sql};
        """

        with self.db.session() as conn:
            total = int(conn.execute(count_sql, params).fetchone()["total"])
            max_page = max(0, -(-total // safe_page_size) - 1) if total > 0 else 0
            safe_page = max(0, min(int(page), max_page))
            offset = safe_page * safe_page_size

            data_sql = f"""
                SELECT
                    {_GARMENT_LIST_COLS},
                    l.codigo AS lote_codigo,
                    l.pedido AS lote_pedido,
                    c.id     AS company_id,
                    c.nombre AS company_nombre
                FROM garments g
                INNER JOIN lots l      ON l.id = g.lot_id
                INNER JOIN companies c ON c.id = l.company_id
                WHERE {where_sql}
                ORDER BY g.codigo DESC, g.id DESC
                LIMIT ? OFFSET ?;
            """
            rows = conn.execute(data_sql, [*params, safe_page_size, offset]).fetchall()
            records = [
                self._row_to_garment(conn, r, include_measures=False, include_qr_image=False)
                for r in rows
            ]

        return PageResult(items=records, total=total, page=safe_page, page_size=safe_page_size)

    def get_garment_detail(self, codigo_or_id: Any) -> Optional[GarmentRecord]:
        """Recupera una prenda con todas sus medidas dimensionales, rutas de imágenes y PDF."""
        by_id = isinstance(codigo_or_id, int)
        cond = "g.id = ?" if by_id else "g.codigo = ?"
        sql = f"""
            SELECT
                g.*,
                l.codigo AS lote_codigo,
                l.pedido AS lote_pedido,
                c.id     AS company_id,
                c.nombre AS company_nombre
            FROM garments g
            INNER JOIN lots l      ON l.id = g.lot_id
            INNER JOIN companies c ON c.id = l.company_id
            WHERE {cond};
        """
        with self.db.session() as conn:
            row = conn.execute(sql, (codigo_or_id,)).fetchone()
            if not row:
                return None
            return self._row_to_garment(conn, row, include_measures=True)

    def record_inspection(
        self,
        company_name: str,
        lot_code: str,
        genero: str,
        talla: str,
        huecos: int,
        corridos: int,
        estado: str,
        color_estado: str = "#111111",
        pedido: str = "",
        codigo_prenda: Optional[str] = None,
        dt: Optional[datetime] = None,
        fecha_display_override: Optional[str] = None,
        media_paths: Optional[Dict[str, str]] = None,
        pdf_path: str = "",
        qr_serial: str = "",
        qr_url: str = "",
        qr_path: str = "",
        qr_image: Optional[bytes] = None,
        patrones: Optional[Sequence[str]] = None,
        colores: Optional[Sequence[Tuple[str, str]]] = None,
        detalles_medidas: Optional[Dict[str, Dict[str, Any]]] = None,
        metrics_frontal: Optional[Dict[str, float]] = None,
        metrics_posterior: Optional[Dict[str, float]] = None,
    ) -> GarmentRecord:
        """Guarda una inspección completa (prenda, rutas de imágenes, PDF y tabla de medidas) en una transacción."""
        lot_id = self.ensure_lot(company_name, lot_code, pedido=pedido)
        code = (codigo_prenda or "").strip() or self.next_garment_code()
        est = normalize_estado(estado)
        iso, disp = format_date_es(dt)
        if fecha_display_override:
            disp = fecha_display_override

        mp = media_paths or {}
        final_pdf = pdf_path or mp.get("pdf_path", "")
        pat_json = json.dumps(list(patrones or []), ensure_ascii=False)
        col_json = json.dumps([list(c) for c in (colores or [])], ensure_ascii=False)

        with self.db.session() as conn:
            cur = conn.execute(
                """
                INSERT INTO garments (
                    codigo, lot_id, genero, talla, huecos, corridos, estado, color_estado,
                    fecha_iso, fecha_display,
                    img_frontal_orig, img_posterior_orig,
                    img_frontal_defects, img_posterior_defects,
                    img_frontal_measures, img_posterior_measures,
                    pdf_path, qr_serial, qr_url, qr_path, qr_image,
                    patrones_json, colores_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    code,
                    lot_id,
                    genero,
                    talla,
                    int(huecos),
                    int(corridos),
                    est,
                    color_estado,
                    iso,
                    disp,
                    to_relative_media_path(mp.get("img_frontal_orig", "")),
                    to_relative_media_path(mp.get("img_posterior_orig", "")),
                    to_relative_media_path(mp.get("img_frontal_defects", "")),
                    to_relative_media_path(mp.get("img_posterior_defects", "")),
                    to_relative_media_path(mp.get("img_frontal_measures", "")),
                    to_relative_media_path(mp.get("img_posterior_measures", "")),
                    to_relative_media_path(final_pdf),
                    qr_serial or "",
                    qr_url or "",
                    to_relative_media_path(qr_path or ""),
                    qr_image,
                    pat_json,
                    col_json,
                ),
            )
            garment_id = int(cur.lastrowid)

            if detalles_medidas:
                mf = metrics_frontal or {}
                mpost = metrics_posterior or {}
                measure_rows = []
                for idx, (param_name, info) in enumerate(detalles_medidas.items()):
                    avg_val = float(info.get("valor", 0.0) or 0.0)
                    f_val = float(mf.get(param_name, avg_val) or 0.0)
                    p_val = float(mpost.get(param_name, avg_val) or 0.0)
                    ref_val = info.get("referencia")
                    tol_val = info.get("tolerancia")
                    diff_val = info.get("diferencia")
                    passed = 1 if info.get("aprobado", True) else 0
                    measure_rows.append(
                        (
                            garment_id,
                            idx,
                            param_name,
                            round(f_val, 2),
                            round(p_val, 2),
                            round(avg_val, 2),
                            float(ref_val) if ref_val is not None else None,
                            float(tol_val) if tol_val is not None else None,
                            float(diff_val) if diff_val is not None else None,
                            passed,
                        )
                    )
                conn.executemany(
                    """
                    INSERT INTO garment_measures (
                        garment_id, orden, parametro, frontal, posterior, promedio,
                        referencia, tolerancia, diferencia, aprobado
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    measure_rows,
                )

        detail = self.get_garment_detail(garment_id)
        assert detail is not None
        return detail

    def save_garment_qr(
        self,
        codigo_prenda: str,
        qr_serial: str,
        qr_url: str,
        qr_path: str,
        qr_image: Optional[bytes],
    ) -> bool:
        """Actualiza en SQLite el código QR (serial, URL, ruta y bytes PNG) de una prenda existente."""
        with self.db.session() as conn:
            cur = conn.execute(
                """
                UPDATE garments
                SET qr_serial = ?, qr_url = ?, qr_path = ?, qr_image = ?
                WHERE codigo = ?;
                """,
                (
                    qr_serial or "",
                    qr_url or "",
                    to_relative_media_path(qr_path or ""),
                    qr_image,
                    codigo_prenda.strip(),
                ),
            )
            return cur.rowcount > 0

    # =========================================================================
    # 4. HELPERS INTERNOS
    # =========================================================================
    @staticmethod
    def _escape_like(term: str) -> str:
        return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    def _row_to_garment(
        self, conn, r, include_measures: bool = False, include_qr_image: bool = True
    ) -> GarmentRecord:
        try:
            patrones = list(json.loads(r["patrones_json"] or "[]"))
        except Exception:
            patrones = []
        try:
            raw_cols = json.loads(r["colores_json"] or "[]")
            colores = [(str(c[0]), str(c[1])) for c in raw_cols if len(c) >= 2]
        except Exception:
            colores = []

        medidas: List[MeasureRecord] = []
        if include_measures:
            m_rows = conn.execute(
                """
                SELECT parametro, frontal, posterior, promedio, referencia, tolerancia, diferencia, aprobado
                FROM garment_measures
                WHERE garment_id = ?
                ORDER BY orden ASC, id ASC;
                """,
                (r["id"],),
            ).fetchall()
            medidas = [
                MeasureRecord(
                    parametro=m["parametro"],
                    frontal=float(m["frontal"]),
                    posterior=float(m["posterior"]),
                    promedio=float(m["promedio"]),
                    referencia=float(m["referencia"]) if m["referencia"] is not None else None,
                    tolerancia=float(m["tolerancia"]) if m["tolerancia"] is not None else None,
                    diferencia=float(m["diferencia"]) if m["diferencia"] is not None else None,
                    aprobado=bool(m["aprobado"]),
                )
                for m in m_rows
            ]

        row_keys = r.keys()
        raw_qr_img = r["qr_image"] if (include_qr_image and "qr_image" in row_keys) else None
        qr_image_bytes = bytes(raw_qr_img) if raw_qr_img is not None else None

        return GarmentRecord(
            id=int(r["id"]),
            codigo=r["codigo"],
            lot_id=int(r["lot_id"]),
            lote=r["lote_codigo"],
            company_id=int(r["company_id"]),
            empresa=r["company_nombre"],
            pedido=r["lote_pedido"],
            genero=r["genero"],
            talla=r["talla"],
            huecos=int(r["huecos"]),
            corridos=int(r["corridos"]),
            estado=r["estado"],
            color_estado=r["color_estado"],
            fecha_iso=r["fecha_iso"],
            fecha_display=r["fecha_display"],
            img_frontal_orig=resolve_media_path(r["img_frontal_orig"]),
            img_posterior_orig=resolve_media_path(r["img_posterior_orig"]),
            img_frontal_defects=resolve_media_path(r["img_frontal_defects"]),
            img_posterior_defects=resolve_media_path(r["img_posterior_defects"]),
            img_frontal_measures=resolve_media_path(r["img_frontal_measures"]),
            img_posterior_measures=resolve_media_path(r["img_posterior_measures"]),
            pdf_path=resolve_media_path(r["pdf_path"]),
            qr_serial=r["qr_serial"] if "qr_serial" in row_keys else "",
            qr_url=r["qr_url"] if "qr_url" in row_keys else "",
            qr_path=resolve_media_path(r["qr_path"]) if "qr_path" in row_keys else "",
            qr_image=qr_image_bytes,
            patrones=patrones,
            colores=colores,
            medidas=medidas,
        )
