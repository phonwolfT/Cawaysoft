import os
import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Tuple

class DataManager:
    """Manejo de tolerancias de referencia, validación de prendas e historial de mediciones."""

    def __init__(self, dimensions_csv: str = "assets/dimensions.csv", output_csv: str = "output/medidas_chompa.csv"):
        self.dimensions_csv = dimensions_csv
        self.output_csv = output_csv
        self.df_dimensions = self._load_dimensions()

    def _load_dimensions(self) -> pd.DataFrame:
        if os.path.exists(self.dimensions_csv):
            try:
                return pd.read_csv(self.dimensions_csv)
            except Exception as e:
                print(f"⚠️ [DataManager] Error leyendo {self.dimensions_csv}: {e}")
        return pd.DataFrame()

    def get_genders(self) -> List[str]:
        if not self.df_dimensions.empty and 'genero' in self.df_dimensions.columns:
            return sorted(list(self.df_dimensions['genero'].unique()))
        return ["Masculino", "Femenino"]

    def get_sizes(self, gender: Optional[str] = None) -> List[str]:
        if not self.df_dimensions.empty and 'talla' in self.df_dimensions.columns:
            if gender and 'genero' in self.df_dimensions.columns:
                filtered = self.df_dimensions[self.df_dimensions['genero'] == gender]
                return list(filtered['talla'].unique())
            return list(self.df_dimensions['talla'].unique())
        return ["S", "M", "L", "XL"]

    def get_reference_values(self, gender: str, size: str) -> Optional[pd.Series]:
        if self.df_dimensions.empty:
            return None
        match = self.df_dimensions[(self.df_dimensions['genero'] == gender) & (self.df_dimensions['talla'] == size)]
        if not match.empty:
            return match.iloc[0]
        return None

    def evaluate_inspection(self, metrics: Dict[str, Any], gender: str, size: str) -> Dict[str, Any]:
        """Compara las métricas medidas contra la tabla de tolerancias y asigna el estado final."""
        ref = self.get_reference_values(gender, size)
        checks = {}
        has_dimension_failure = False
        has_unmeasurable = False

        if ref is not None:
            # Lista de validaciones (clave_medida, clave_ref, clave_tol)
            comparisons = [
                ("Contorno de Pecho", "ancho_pecho", "tol_pecho"),
                ("Ancho de Cuello", "ancho_cuello", "tol_cuello"),
                ("Largo manga izquierda", "largo_manga", "tol_largo_manga"),
                ("Largo manga derecha", "largo_manga", "tol_largo_manga"),
                ("Ancho manga izquierda", "sisa", "tol_sisa"),
                ("Ancho manga derecha", "sisa", "tol_sisa"),
                ("Ancho puño izquierdo", "punio", "tol_punio"),
                ("Ancho puño derecho", "punio", "tol_punio"),
            ]

            for key, ref_col, tol_col in comparisons:
                val = metrics.get(key, None)
                ref_val = float(ref.get(ref_col, 0.0))
                tol = float(ref.get(tol_col, 0.0))
                if tol <= 0:
                    tol = 0.5  # Margen mínimo de seguridad industrial si el CSV tenía 0

                if val is None or not np.isfinite(val):
                    has_unmeasurable = True
                    checks[key] = {
                        "valor": None,
                        "referencia": ref_val,
                        "tolerancia": tol,
                        "diferencia": None,
                        "aprobado": False,
                        "no_medible": True,
                    }
                    continue

                val_f = float(val)
                diff = abs(val_f - ref_val)
                passed = diff <= tol
                if not passed:
                    has_dimension_failure = True
                checks[key] = {
                    "valor": val_f,
                    "referencia": ref_val,
                    "tolerancia": tol,
                    "diferencia": round(diff, 2),
                    "aprobado": bool(passed),
                    "no_medible": False,
                }

        puntos_corridos = int(metrics.get("Conteo puntos corridos", 0) or 0)
        huecos = int(metrics.get("Conteo huecos", 0) or 0)

        # Estado global: Aprobado | Rechazado | Revisión
        if has_dimension_failure:
            status = "RECHAZADO"
            status_color = "#E53935"  # Rojo
        elif has_unmeasurable or puntos_corridos > 0 or huecos > 0:
            status = "REVISIÓN"
            status_color = "#FFB300"  # Ámbar
        else:
            status = "APROBADO"
            status_color = "#43A047"  # Verde

        return {
            "estado": status,
            "color": status_color,
            "dimensiones_falladas": has_dimension_failure,
            "dimensiones_no_medibles": has_unmeasurable,
            "conteo_defectos": puntos_corridos + huecos,
            "detalles": checks,
        }

    def save_record(self, metrics: Dict[str, Any]) -> bool:
        """Anexa la medición actual al archivo CSV del historial de producción."""
        try:
            os.makedirs(os.path.dirname(self.output_csv), exist_ok=True)
            df = pd.DataFrame([metrics])
            file_exists = os.path.isfile(self.output_csv)
            df.to_csv(self.output_csv, mode='a', index=False, header=not file_exists, encoding='utf-8')
            return True
        except Exception as e:
            print(f"❌ [DataManager] Error al guardar en {self.output_csv}: {e}")
            return False
