# CawaySoft — Sistema Robótico de Control de Calidad Textil

Aplicación de escritorio en **Python (PyQt6 + YOLOv8/PyTorch + OpenCV + SQLite)** para inspección automatizada de prendas textiles: medición dimensional por visión artificial (homografía + ArUco + detección de pose), detección de defectos (huecos y corridos), generación de reportes PDF con códigos QR y almacenamiento local en SQLite.

---

## Estructura del proyecto

```text
cawaysoft/
├── front/                      # Interfaz gráfica (PyQt6), IA, visión artificial y hardware
│   ├── app.py                  # Punto de entrada principal de la aplicación
│   ├── run.bat                 # Lanzador rápido en Windows
│   ├── requirements.txt        # Dependencias completas de Python
│   ├── .env                    # (No está en Git — descargar de Drive) Variables de entorno
│   ├── models/                 # (No está en Git — descargar de Drive) Modelos entrenados (.pt)
│   │   ├── best.pt             # Modelo de detección de puntos clave / medidas
│   │   └── bestdefect.pt       # Modelo de detección de defectos
│   ├── assets/                 # Tabla de tolerancias (dimensions.csv) e íconos
│   ├── core/                   # Motores de IA, homografía, mediciones y reportes PDF de prenda
│   ├── hardware/               # Controladores de cámara (Mock / Hikrobot) y PLC Siemens
│   ├── imagenes-prueva/        # Imágenes de prueba (frontal.jpg y posterior.jpg)
│   └── ui/                     # Pantallas y componentes de PyQt6
├── back/                       # Paquete Python local de persistencia y reportes QR
│   ├── db/                     # SQLite (cawaysoft.db), repositorio SQL, modelos y MediaStorage
│   ├── qr/                     # Generación de QR, servidor HTTP local (puerto 8765) y PDF de lote
│   └── tests/                  # Pruebas unitarias del backend
├── Pipfile                     # Configuración de Pipenv (Python 3.11)
└── infoconfigure.txt           # Notas de configuración del servidor QR local / dominio
```

> **Nota sobre `back/`:** El backend no es un servidor independiente que debas ejecutar aparte. Es un paquete Python local que `front` importa y arranca automáticamente (incluyendo SQLite y el servidor HTTP de reportes QR en segundo plano).

---

## Requisitos previos

- **Sistema operativo:** Windows 10/11 (recomendado para `run.bat` y hardware industrial).
- **Python:** `3.11`
- **GPU (recomendado):** NVIDIA con soporte CUDA 12.1 (ej. RTX 3060) para inferencia rápida con PyTorch.
- **Git** instalado.

---

## Instalación paso a paso

### 1. Clonar el repositorio

```bash
git clone https://github.com/phonwolfT/Cawaysoft.git
cd Cawaysoft
```

### 2. Crear y activar el entorno virtual (Python 3.11)

Con `venv`:

```bash
py -3.11 -m venv .venv
# En PowerShell:
.\.venv\Scripts\Activate.ps1
# En Git Bash:
source .venv/Scripts/activate
```

*(También puedes usar `pipenv install` si trabajas con Pipenv; asegúrate de tener `fpdf2` instalado).*

### 3. Instalar dependencias

```bash
pip install --upgrade pip
pip install -r front/requirements.txt
```

---

## Descarga de modelos de IA y `.env` desde Google Drive

Los modelos entrenados (`.pt`) y el archivo `.env` están excluidos de Git (`.gitignore`) por peso y seguridad. Se encuentran almacenados en la siguiente carpeta de Google Drive:

- **Enlace de Drive:** https://drive.google.com/drive/folders/1Yg09cci6KyjgqYckK8QSBfpdgJBhMJYL?usp=sharing

### Opción A: Descargar por comando con `gdown` (recomendado)

1. Instala `gdown`:
   ```bash
   pip install gdown
   ```

2. Desde la carpeta raíz del proyecto (`cawaysoft/`), descarga el contenido directamente dentro de `front/`:
   ```bash
   gdown --folder "https://drive.google.com/drive/folders/1Yg09cci6KyjgqYckK8QSBfpdgJBhMJYL" -O front/
   ```

3. **Verifica el nombre de la carpeta de modelos:** el código busca exactamente `front/models/best.pt` y `front/models/bestdefect.pt`. Si en Drive la carpeta se llama `modelos`, renómbrala a `models`:
   ```bash
   # En Git Bash:
   mv front/modelos front/models

   # En PowerShell:
   Rename-Item -Path front\modelos -NewName models
   ```

### Opción B: Descarga manual

1. Abre el enlace de Google Drive en tu navegador y descarga la carpeta completa.
2. Coloca los archivos en estas rutas exactas:
   - `front/models/best.pt`
   - `front/models/bestdefect.pt`
   - `front/.env`

---

## Configuración de variables de entorno (`front/.env`)

El archivo `front/.env` debe contener las siguientes variables:

```ini
API_ROBOFLOW="tu_api_key"
API_ROBOFLOW_WORKSPACE="tu_workspace"
API_ROBOFLOW_PROJECT="tu_proyecto"

# Modo local automático (detecta tu IP local y usa el puerto 8765)
# Cuando tengas dominio propio, cámbialo por: https://tudominio.com/reporte
PUBLIC_REPORT_BASE_URL="AUTO_LOCAL"
LOCAL_QR_PORT="8765"
```

---

## Ejecución

### Iniciar la aplicación completa

Desde la carpeta raíz del proyecto (`cawaysoft/`):

```bash
python -m front.app
```

O ejecutando directamente el lanzador en Windows:

```cmd
front\run.bat
```

Al abrir la aplicación:
1. Se inicializa automáticamente la base de datos SQLite en `back/db/cawaysoft.db`.
2. Se inicia el servidor HTTP local de reportes QR en `http://<IP_LOCAL>:8765/reporte/prenda/<SERIAL>`.
3. Se precargan los modelos de IA en segundo plano.

### Ejecutar pruebas unitarias del backend

```bash
python -m unittest back.tests.test_repository
```

---

## Reportes PDF y Códigos QR en red local

- Mientras `PUBLIC_REPORT_BASE_URL="AUTO_LOCAL"`, cada código QR apunta a `http://<IP_LOCAL>:8765/reporte/prenda/<SERIAL>`.
- Cualquier celular conectado al **mismo Wi-Fi** puede escanear el QR y abrir el PDF de la prenda directamente mientras la aplicación esté abierta.
- **Firewall de Windows:** si el celular no logra abrir el enlace, permite el tráfico entrante en el puerto TCP **8765** para redes privadas en el Firewall de Windows.
- **Migración a dominio propio:** cambia `PUBLIC_REPORT_BASE_URL` en `front/.env` por tu dominio (por ejemplo `https://tudominio.com/reporte`) y regenera el reporte PDF consolidado del lote.

---

## Hardware industrial (opcional)

La aplicación funciona por defecto en modo simulación (`MockCamera` + `MockPLC`) usando las imágenes de `front/imagenes-prueva/`. Para usar hardware real:

- **Cámara industrial Hikrobot (GigE/USB):** instalar **Hikrobot MVS SDK** y disponer de la carpeta `MvImport/` accesible para Python (requerida por `front/hardware/camera/hik_camera.py`).
- **PLC Siemens (LOGO! / S7):** requiere `python-snap7` (ya incluido en `front/requirements.txt`) y conectividad Ethernet al PLC configurado en `front/hardware/plc/plc_client.py`.
