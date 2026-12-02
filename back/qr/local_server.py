import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Optional
from urllib.parse import unquote

from ..db.connection import DatabaseConnection
from ..db.repository import QualityRepository
from .generator import build_garment_serial


class _ReportRequestHandler(BaseHTTPRequestHandler):
    """Manejador HTTP ligero para servir los PDFs de prendas y lotes en red local."""

    repo: Optional[QualityRepository] = None

    def log_message(self, format: str, *args) -> None:
        # Silenciar logs por cada petición HTTP
        pass

    def do_GET(self) -> None:
        path = unquote(self.path.split("?")[0]).strip("/")
        parts = [p for p in path.split("/") if p]

        # Rutas soportadas:
        #   /reporte/prenda/<CODIGO_O_SERIAL>   (ej. /reporte/prenda/P-0001 o /reporte/prenda/IS-L01-P0001)
        if len(parts) >= 3 and parts[0] == "reporte" and parts[1] == "prenda":
            token = parts[2].upper()
            pdf_file = self._resolve_garment_pdf(token)
            if pdf_file and pdf_file.exists():
                self._serve_pdf(pdf_file)
                return

        self._send_not_found(path)

    def _resolve_garment_pdf(self, token: str) -> Optional[Path]:
        if self.repo is None:
            return None
        # 1. Buscar directamente por código P-XXXX
        rec = self.repo.get_garment_detail(token)
        if rec and rec.pdf_path and os.path.exists(rec.pdf_path):
            return Path(rec.pdf_path)

        # 2. Si viene como serial (ej. IS-L01-P0001), extraer la parte P0001 -> P-0001
        last = token.split("-")[-1]
        if last.startswith("P") and last[1:].isdigit():
            code = f"P-{int(last[1:]):04d}"
            rec = self.repo.get_garment_detail(code)
            if rec and rec.pdf_path and os.path.exists(rec.pdf_path):
                return Path(rec.pdf_path)
        return None

    def _serve_pdf(self, pdf_path: Path) -> None:
        data = pdf_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", f'inline; filename="{pdf_path.name}"')
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_not_found(self, requested: str) -> None:
        html = (
            "<html><head><meta charset='utf-8'><title>CawaySoft QR</title></head>"
            "<body style='font-family:Segoe UI,sans-serif;padding:30px;color:#111827;'>"
            "<h2>Reporte PDF no encontrado</h2>"
            f"<p>No se encontró un PDF asociado a la ruta: <code>{requested}</code></p>"
            "</body></html>"
        ).encode("utf-8")
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)


class LocalReportServer:
    """Servidor HTTP en segundo plano (daemon) para abrir los PDFs al escanear los QRs en modo local."""

    def __init__(self, repository: Optional[QualityRepository] = None, host: str = "0.0.0.0", port: int = 8765):
        self.repo = repository or QualityRepository(DatabaseConnection())
        self.host = host
        self.port = int(port)
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[Thread] = None

    def start(self) -> int:
        if self._httpd is not None:
            return self.port
        _ReportRequestHandler.repo = self.repo
        try:
            self._httpd = ThreadingHTTPServer((self.host, self.port), _ReportRequestHandler)
        except OSError:
            # Si el puerto 8765 ya está ocupado por otra instancia, elegir uno libre o ignorar
            return self.port
        self._thread = Thread(target=self._httpd.serve_forever, name="CawaySoftLocalQRServer", daemon=True)
        self._thread.start()
        return self.port

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
