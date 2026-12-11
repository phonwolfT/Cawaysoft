import time
import cv2
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple

class MeasurementEngine:
    """Calcula distancias anatómicas de la prenda y dibuja anotaciones visuales de inspección."""

    @staticmethod
    def calculate_metrics(kpts_cm: np.ndarray, is_flipped: bool = False,
                          img_dir1: Optional[str] = None, img_dir2: Optional[str] = None,
                          conteo_corridos: int = 0, conteo_huecos: int = 0) -> Dict[str, Any]:
        """Calcula las medidas en cm a partir de los puntos transformados."""
        def dist(idx1: int, idx2: int) -> Optional[float]:
            if kpts_cm is None or idx1 >= len(kpts_cm) or idx2 >= len(kpts_cm):
                return None
            p1 = kpts_cm[idx1]
            p2 = kpts_cm[idx2]
            if not (np.isfinite(p1).all() and np.isfinite(p2).all()):
                return None
            d = float(np.linalg.norm(p1 - p2))
            if d > 40.0:
                d = d * 0.95  # Ajuste empírico de distorsión óptica para distancias largas
            return round(d, 2)

        # Mapeo de keypoints anatómicos
        if not is_flipped:
            largo_manga_izq = dist(2, 4)
            largo_manga_der = dist(3, 6)
            ancho_manga_izq = dist(2, 8)
            ancho_manga_der = dist(3, 9)
            ancho_puno_izq = dist(4, 5)
            ancho_puno_der = dist(6, 7)
        else:
            # En modo volteado, se intercambia la izquierda y derecha para mantener correspondencia
            largo_manga_izq = dist(3, 6)
            largo_manga_der = dist(2, 4)
            ancho_manga_izq = dist(3, 9)
            ancho_manga_der = dist(2, 8)
            ancho_puno_izq = dist(6, 7)
            ancho_puno_der = dist(4, 5)

        extra = {}
        if len(kpts_cm) >= 16:
            extra = {
                "Ancho de Cintura": dist(10, 11),
                "Ancho de Pretina": dist(12, 13),
                "Largo de Cuerpo": dist(14, 15),
            }

        res = {
            "img_dir1": img_dir1,
            "img_dir2": img_dir2,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "Contorno de Pecho": dist(8, 9),
            "Ancho de Cuello": dist(0, 1),
            "Largo manga izquierda": largo_manga_izq,
            "Largo manga derecha": largo_manga_der,
            "Ancho manga izquierda": ancho_manga_izq,
            "Ancho manga derecha": ancho_manga_der,
            "Ancho puño izquierdo": ancho_puno_izq,
            "Ancho puño derecho": ancho_puno_der,
        }
        res.update(extra)
        res["Conteo puntos corridos"] = conteo_corridos
        res["Conteo huecos"] = conteo_huecos
        return res

    @staticmethod
    def _draw_cota(canvas: np.ndarray,
                   p1: Tuple[int, int],
                   p2: Tuple[int, int],
                   color: Tuple[int, int, int],
                   val_str: str = "",
                   thickness: int = 3,
                   font_scale: float = 0.7) -> None:
        """
        Dibuja una línea de cota estilo plano técnico:
        - Barras perpendiculares de límite en cada extremo (topes).
        - Flechas (punteros) en ambos extremos apuntando hacia el límite con su color correspondiente.
        - Línea de cota con el valor centrado en una etiqueta legible.
        """
        x1, y1 = int(p1[0]), int(p1[1])
        x2, y2 = int(p2[0]), int(p2[1])
        dx = float(x2 - x1)
        dy = float(y2 - y1)
        length = float(np.hypot(dx, dy))
        if length < 4.0:
            return

        ux, uy = dx / length, dy / length
        px, py = -uy, ux  # Vector perpendicular unitario

        line_t = max(3, thickness)
        tick_half = max(26, int(line_t * 8.0))
        arrow_len = min(max(34, int(line_t * 11.0)), int(length * 0.36))
        arrow_half_w = max(14, int(line_t * 4.5))
        notch_len = arrow_len * 0.72  # Escotadura interior para estilo de puntero técnico

        # 1. Línea principal entre extremos (borde oscuro + color para contraste)
        cv2.line(canvas, (x1, y1), (x2, y2), (10, 15, 25), thickness=line_t + 2, lineType=cv2.LINE_AA)
        cv2.line(canvas, (x1, y1), (x2, y2), color, thickness=line_t, lineType=cv2.LINE_AA)

        # 2. Barras perpendiculares de límite en cada extremo (topes)
        for (ex, ey) in ((x1, y1), (x2, y2)):
            tx1 = int(round(ex - px * tick_half))
            ty1 = int(round(ey - py * tick_half))
            tx2 = int(round(ex + px * tick_half))
            ty2 = int(round(ey + py * tick_half))
            cv2.line(canvas, (tx1, ty1), (tx2, ty2), (10, 15, 25), thickness=line_t + 3, lineType=cv2.LINE_AA)
            cv2.line(canvas, (tx1, ty1), (tx2, ty2), color, thickness=line_t + 1, lineType=cv2.LINE_AA)

        # 3. Punteros (flechas con escotadura tipo plano técnico) en ambos extremos
        b1x, b1y = x1 + ux * arrow_len, y1 + uy * arrow_len
        n1x, n1y = x1 + ux * notch_len, y1 + uy * notch_len
        poly1 = np.array([
            [x1, y1],
            [int(round(b1x + px * arrow_half_w)), int(round(b1y + py * arrow_half_w))],
            [int(round(n1x)), int(round(n1y))],
            [int(round(b1x - px * arrow_half_w)), int(round(b1y - py * arrow_half_w))],
        ], dtype=np.int32)

        b2x, b2y = x2 - ux * arrow_len, y2 - uy * arrow_len
        n2x, n2y = x2 - ux * notch_len, y2 - uy * notch_len
        poly2 = np.array([
            [x2, y2],
            [int(round(b2x + px * arrow_half_w)), int(round(b2y + py * arrow_half_w))],
            [int(round(n2x)), int(round(n2y))],
            [int(round(b2x - px * arrow_half_w)), int(round(b2y - py * arrow_half_w))],
        ], dtype=np.int32)

        for poly in (poly1, poly2):
            cv2.fillPoly(canvas, [poly], color, lineType=cv2.LINE_AA)
            cv2.polylines(canvas, [poly], True, (10, 15, 25), thickness=max(2, line_t // 2), lineType=cv2.LINE_AA)

        # 4. Etiqueta de medida en el centro (o desplazada si es puño corto para no tapar las flechas)
        if val_str:
            mx, my = (x1 + x2) // 2, (y1 + y2) // 2
            font_t = max(2, int(round(font_scale * 2.2)))
            (tw, th), _ = cv2.getTextSize(val_str, cv2.FONT_HERSHEY_SIMPLEX, font_scale, font_t)
            pad_x, pad_y = max(8, int(tw * 0.12)), max(6, int(th * 0.35))

            if length < (tw + arrow_len * 2.2):
                offset = tick_half + th + pad_y * 2 + 8
                w_canvas = canvas.shape[1]
                # Desplazar hacia adentro del lienzo para que no se corte en los bordes
                cand1_x = int(round(mx + px * offset))
                cand2_x = int(round(mx - px * offset))
                if abs(cand1_x - w_canvas // 2) <= abs(cand2_x - w_canvas // 2):
                    mx, my = cand1_x, int(round(my + py * offset))
                else:
                    mx, my = cand2_x, int(round(my - py * offset))

            rx1, ry1 = mx - tw // 2 - pad_x, my - th // 2 - pad_y
            rx2, ry2 = mx + tw // 2 + pad_x, my + th // 2 + pad_y

            cv2.rectangle(canvas, (rx1, ry1), (rx2, ry2), (15, 23, 42), -1)
            cv2.rectangle(canvas, (rx1, ry1), (rx2, ry2), color, max(2, line_t - 1), cv2.LINE_AA)
            cv2.putText(canvas, val_str, (mx - tw // 2, my + th // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), font_t, cv2.LINE_AA)

    @staticmethod
    def draw_defects(image: np.ndarray,
                     df_huecos: Optional[pd.DataFrame] = None,
                     df_corridos: Optional[pd.DataFrame] = None) -> np.ndarray:
        """Imagen procesada SOLO con defectos (huecos y puntos corridos). Pantalla "Defectos"."""
        return MeasurementEngine.draw_inspection_results(image, None, df_huecos, df_corridos)

    @staticmethod
    def draw_measurements(image: np.ndarray,
                          listado_puntos: Optional[np.ndarray],
                          eval_checks: Optional[Dict[str, Any]] = None,
                          is_flipped: bool = False) -> np.ndarray:
        """Imagen procesada SOLO con keypoints y cotas con semáforo. Pantalla "Medidas"."""
        return MeasurementEngine.draw_inspection_results(
            image, listado_puntos, None, None, eval_checks=eval_checks, is_flipped=is_flipped)

    @staticmethod
    def draw_inspection_results(image: np.ndarray,
                                listado_puntos: Optional[np.ndarray],
                                df_huecos: Optional[pd.DataFrame] = None,
                                df_corridos: Optional[pd.DataFrame] = None,
                                eval_checks: Optional[Dict[str, Any]] = None,
                                is_flipped: bool = False) -> np.ndarray:
        """
        Dibuja keypoints, recuadro de prenda, cajas de defectos y
        LÍNEAS DE COTA con semáforo (Verde si cumple, Rojo si falla) y etiqueta de medida.
        """
        if image is None:
            return image
        canvas = image.copy()
        h, w = canvas.shape[:2]
        thickness = max(2, int(w / 1200))
        font_scale_main = w / 2000
        font_scale_defect = w / 2600

        # -------------------------------------------------------------
        # 1. PUNTOS CLAVE Y LÍNEAS DE COTA CON SEMÁFORO
        # -------------------------------------------------------------
        if listado_puntos is not None and len(listado_puntos) > 0:
            # Dibujar los keypoints circulares
            for i, pt in enumerate(listado_puntos):
                x, y = int(pt[0]), int(pt[1])
                cv2.circle(canvas, (x, y), int(thickness * 2.2), (0, 229, 255), -1)  # Cyan neón
                cv2.circle(canvas, (x, y), int(thickness * 2.2), (0, 0, 0), 1)
                cv2.putText(canvas, str(i), (x + 8, y - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, font_scale_defect, (255, 255, 255), max(1, thickness - 1), cv2.LINE_AA)

            # Bounding box global de la prenda
            x_min, y_min = np.min(listado_puntos, axis=0) - 40
            x_max, y_max = np.max(listado_puntos, axis=0) + 40
            x_min, y_min = max(0, int(x_min)), max(0, int(y_min))
            x_max, y_max = min(w, int(x_max)), min(h, int(y_max))

            cv2.rectangle(canvas, (x_min, y_min), (x_max, y_max), (0, 200, 83), thickness)
            cv2.putText(canvas, "PRENDA DETECTADA", (x_min, max(25, y_min - 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale_main, (0, 230, 118), thickness, cv2.LINE_AA)

            # Mapeo de pares anatómicos para dibujar cotas: (nombre_param, idx1, idx2)
            if not is_flipped:
                dim_pairs = [
                    ("Contorno de Pecho", 8, 9),
                    ("Ancho de Cuello", 0, 1),
                    ("Largo manga izquierda", 2, 4),
                    ("Largo manga derecha", 3, 6),
                    ("Ancho manga izquierda", 2, 8),
                    ("Ancho manga derecha", 3, 9),
                    ("Ancho puño izquierdo", 4, 5),
                    ("Ancho puño derecho", 6, 7),
                    ("Ancho de Cintura", 10, 11),
                    ("Ancho de Pretina", 12, 13),
                    ("Largo de Cuerpo", 14, 15),
                ]
            else:
                dim_pairs = [
                    ("Contorno de Pecho", 8, 9),
                    ("Ancho de Cuello", 0, 1),
                    ("Largo manga izquierda", 3, 6),
                    ("Largo manga derecha", 2, 4),
                    ("Ancho manga izquierda", 3, 9),
                    ("Ancho manga derecha", 2, 8),
                    ("Ancho puño izquierdo", 6, 7),
                    ("Ancho puño derecho", 4, 5),
                    ("Ancho de Cintura", 10, 11),
                    ("Ancho de Pretina", 12, 13),
                    ("Largo de Cuerpo", 14, 15),
                ]

            font_scale_cota = max(0.55, font_scale_defect * 1.1)
            for param_name, i1, i2 in dim_pairs:
                if i1 < len(listado_puntos) and i2 < len(listado_puntos):
                    p1 = listado_puntos[i1]
                    p2 = listado_puntos[i2]
                    if (p1[0] == 0 and p1[1] == 0) or (p2[0] == 0 and p2[1] == 0):
                        continue

                    # Determinar aprobación y valor numérico
                    is_ok = True
                    val_str = ""
                    if eval_checks and param_name in eval_checks:
                        is_ok = eval_checks[param_name].get("aprobado", True)
                        v = eval_checks[param_name].get("valor", None)
                        if v is not None:
                            val_str = f"{v:.1f} cm"

                    # Color semáforo: Verde si cumple, Rojo si falla
                    color = (0, 230, 118) if is_ok else (30, 30, 255)  # BGR: Verde o Rojo

                    MeasurementEngine._draw_cota(
                        canvas,
                        (int(p1[0]), int(p1[1])),
                        (int(p2[0]), int(p2[1])),
                        color,
                        val_str=val_str,
                        thickness=max(3, thickness),
                        font_scale=font_scale_cota,
                    )

        # -------------------------------------------------------------
        # 2. DEFECTOS: HUECOS (Ámbar / Naranja)
        # -------------------------------------------------------------
        color_huecos = (0, 140, 255)
        if df_huecos is not None and not df_huecos.empty:
            for _, row in df_huecos.iterrows():
                x1, y1 = int(row['xmin']), int(row['ymin'])
                x2, y2 = int(row['xmax']), int(row['ymax'])
                conf = row['confianza']
                cv2.rectangle(canvas, (x1, y1), (x2, y2), color_huecos, max(2, thickness))
                tag = f"HUECO {conf:.0%}"
                cv2.putText(canvas, tag, (x1, max(20, y1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, font_scale_defect, (0, 0, 0), thickness + 1, cv2.LINE_AA)
                cv2.putText(canvas, tag, (x1, max(20, y1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, font_scale_defect, color_huecos, max(1, thickness - 1), cv2.LINE_AA)

        # -------------------------------------------------------------
        # 3. DEFECTOS: HILOS CORRIDOS (Fucsia / Magenta)
        # -------------------------------------------------------------
        color_corridos = (255, 0, 128)
        if df_corridos is not None and not df_corridos.empty:
            for _, row in df_corridos.iterrows():
                x1, y1 = int(row['xmin']), int(row['ymin'])
                x2, y2 = int(row['xmax']), int(row['ymax'])
                conf = row['confianza']
                cv2.rectangle(canvas, (x1, y1), (x2, y2), color_corridos, max(2, thickness))
                tag = f"CORRIDO {conf:.0%}"
                cv2.putText(canvas, tag, (x1, max(20, y1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, font_scale_defect, (0, 0, 0), thickness + 1, cv2.LINE_AA)
                cv2.putText(canvas, tag, (x1, max(20, y1 - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, font_scale_defect, color_corridos, max(1, thickness - 1), cv2.LINE_AA)

        return canvas
