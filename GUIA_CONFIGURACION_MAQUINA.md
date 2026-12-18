# Guía de Configuración y Pruebas — CawaySoft (Máquina Industrial)

Manual paso a paso para instalar, configurar red (Internet + PLC Siemens + cámara Hikrobot), crear el acceso directo y validar el funcionamiento completo de **CawaySoft** en la computadora industrial.

---

## 1. Requisitos previos en la PC industrial

- **Sistema operativo:** Windows 10 / 11 (64 bits).
- **Python:** `3.11` (o entorno virtual `.venv` en la raíz del proyecto).
- **GPU NVIDIA (recomendado):** ej. **RTX 5060** con driver actualizado (576+ para arquitectura Blackwell).
- **SDK de cámara industrial:** **Hikrobot MVS SDK** instalado (provee `MvImport` para cámaras GigE/USB).
- **Modelos de IA y variables de entorno** (descargados desde Drive en `front/`):
  - `front/models/best.pt` (puntos clave / medidas)
  - `front/models/bestdefect.pt` (defectos: huecos y puntos corridos)
  - `front/.env`

---

## 2. Instalación de dependencias y aceleración GPU (CUDA)

Desde la carpeta raíz del proyecto (`Cawaysoft/`):

```powershell
# 1. Crear y activar entorno virtual
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar dependencias base
pip install --upgrade pip
pip install -r front/requirements.txt
```

### Activar GPU NVIDIA RTX 5060 (CUDA 12.8)
Si la PC tiene una **RTX 5060** (arquitectura Blackwell), asegúrate de tener PyTorch con **CUDA 12.8 (`cu128`)**:

```powershell
pip uninstall -y torch torchvision torchaudio
pip install --upgrade torch torchvision --index-url https://download.pytorch.org/whl/cu128
```

Verificar que PyTorch reconoce la GPU:

```powershell
python -c "import torch; print('CUDA:', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO')"
```

Debe mostrar: `CUDA: True NVIDIA GeForce RTX 5060`.

---

## 3. Configuración de Red (Internet + PLC Siemens por el mismo switch TP-Link)

### Topología de red
- **Switch TP-Link** conecta en el mismo cableado:
  - Router de Internet (`192.168.2.1`, subred `192.168.2.x`)
  - Computadora industrial (`Ethernet 2`)
  - PLC Siemens (`192.168.0.3`, puerto TCP `102`)
  - Cámara Hikrobot GigE (si va por Ethernet)

> **Regla importante:** No hace falta configurar nada en el switch TP-Link. La PC usa **dos direcciones IP en el mismo adaptador Ethernet**: la IP de Internet **con puerta de enlace**, y la segunda IP para el PLC **sin puerta de enlace** (si le pones puerta de enlace a la red del PLC, Windows cortará el Internet).

### Opción A — Configuración rápida por CMD (recomendado)
1. Primero ejecuta `ipconfig` para confirmar el nombre de tu adaptador (ej. `Ethernet 2`) y tu puerta de enlace de Internet (ej. `192.168.2.1`).
2. Abre **CMD como Administrador** y ejecuta:

```cmd
netsh interface ip set address name="Ethernet 2" source=static addr=192.168.2.100 mask=255.255.255.0 gateway=192.168.2.1
netsh interface ip add address name="Ethernet 2" addr=192.168.0.100 mask=255.255.255.0
netsh interface ip set dns name="Ethernet 2" source=static addr=192.168.2.1
netsh interface ip add dns name="Ethernet 2" addr=8.8.8.8 index=2
```

### Opción B — Configuración manual por interfaz gráfica (`ncpa.cpl`)
1. Presiona `Win + R`, escribe **`ncpa.cpl`** y pulsa Enter.
2. Clic derecho en **`Ethernet 2`** → **Propiedades** → doble clic en **Protocolo de Internet versión 4 (TCP/IPv4)**.
3. Marca **Usar la siguiente dirección IP** y configura la red de Internet:
   - **Dirección IP:** `192.168.2.100`
   - **Máscara de subred:** `255.255.255.0`
   - **Puerta de enlace predeterminada:** `192.168.2.1`
   - **DNS preferido:** `192.168.2.1` | **DNS alternativo:** `8.8.8.8`
4. Haz clic en **Opciones avanzadas...** → pestaña **Configuración de IP** → en *Direcciones IP* pulsa **Agregar...**:
   - **Dirección IP:** `192.168.0.100`
   - **Máscara de subred:** `255.255.255.0`
   - *(No agregues puerta de enlace adicional).*
5. Pulsa **Aceptar** en todas las ventanas.

*(También dispones de los scripts automáticos `launcher\configurar_red_plc.bat` para aplicar y `launcher\restaurar_red_dhcp.bat` para volver a DHCP).*

### Verificar que Internet y PLC funcionan a la vez
En **CMD** ejecuta:

```cmd
ipconfig
ping 8.8.8.8
ping 192.168.0.3
powershell -Command "Test-NetConnection 192.168.0.3 -Port 102"
```

Resultados esperados:
- `ipconfig`: bajo `Ethernet 2` aparecen **ambas IPv4** (`192.168.0.100` y `192.168.2.100`) y puerta de enlace `192.168.2.1`.
- `ping 8.8.8.8`: `0% perdidos` (Internet activo).
- `ping 192.168.0.3`: `0% perdidos` (`< 1 ms`).
- `Test-NetConnection`: **`TcpTestSucceeded : True`** desde `SourceAddress : 192.168.0.100`.

---

## 4. Lanzadores y Acceso Directo en el Escritorio

En la carpeta raíz (`Cawaysoft/`) tienes:

- **`crear_acceso_directo.bat`**: haz **doble clic una sola vez** para crear el acceso directo **CawaySoft** con el logo oficial en el **Escritorio** y en el **Menú Inicio** (puedes anclarlo a la barra de tareas).
- **`CawaySoft.exe`**: lanzador silencioso para operación diaria (sin ventana negra de consola; si requiere depuración, puede abrirse con `CawaySoft.exe --console`).
- **`CawaySoft.bat`** (o `front\run.bat`): lanzador con consola visible para ver tiempos de IA y mensajes de diagnóstico en tiempo real.

Archivos automáticos de diagnóstico y configuración:
- **Registro de errores (log rotativo):** `front/output/logs/cawaysoft.log`
- **Configuración guardada de cámara y PLC:** `front/output/hardware_config.json`

---

## 5. Configuración dentro de CawaySoft (Cámara + PLC)

Abre **CawaySoft** y ve al menú lateral inferior → **Configuración**:

### 5.1 Configuración de cámara (Hikrobot GigE/USB)
1. **Origen:** selecciona **`Hikrobot GigE/USB`**.
2. Pulsa **`Encontrar`**: en el desplegable **Cámaras** debe aparecer tu cámara (GigE con IP o USB con número de serie).
3. **Captura:** selecciona **`Por disparo`** (disparo por software al tomar cada foto).
4. Pulsa **`Conectar`**: la cámara se conecta automáticamente aplicando la secuencia de iluminación óptima (`GammaEnable=True`, `GammaSelector="User"`, `25.6 FPS`):
   - **Exposición (µs):** `16667`
   - **Ganancia (dB):** `3.0`
   - **Gamma:** `0.45` *(valores < 1.0 aclaran la imagen para evitar fotos oscuras)*
5. Si ajustas manualmente alguno de esos 3 valores, pulsa **`Ajustar parámetros`** (o **`Obtener parámetros`** para leer los valores actuales de la cámara).

### 5.2 Configuración de PLC (Siemens)
1. Verifica los valores:
   - **IP:** `192.168.0.3`
   - **Rack:** `0`
   - **Slot:** `1`
2. Pulsa **`Conectar PLC`**.
3. Debe cambiar a **`Estado: Conectado (192.168.0.3 · R0/S1)`** en verde.

> Todos estos parámetros se guardan automáticamente en `front/output/hardware_config.json` al modificarlos.

---

## 6. Checklist de Pruebas en Máquina

Sigue estas 5 pruebas en orden para confirmar que la máquina está lista para producción:

### Prueba 1 — Verificación de GPU y arranque
1. Inicia con `CawaySoft.bat` la primera vez para ver la consola.
2. Espera ~5–10 segundos hasta ver ambos mensajes:
   - `✅ [PoseDetector] Modelo cargado en GPU: NVIDIA GeForce RTX 5060 (cuda:0, FP16=True)`
   - `✅ [DefectDetector] Modelo cargado y cacheado en GPU: NVIDIA GeForce RTX 5060 (cuda:0)`
   - `🌐 [QR Local Server] Activo en: http://192.168.2.100:8765/reporte/prenda/<SERIAL>`

### Prueba 2 — Verificación visual de estado de hardware
1. Crea o entra a una **Empresa** → inicia un **Nuevo lote** (o abre un lote y pulsa **Nueva inspección**).
2. En la cabecera de **Inspección** revisa las etiquetas superiores derechas:
   - Si estás en pruebas sin cámara: debe decir **`⚠ MODO SIMULACIÓN · fotos de prueba`** (ámbar).
   - Con cámara real y PLC conectados: deben salir en verde **`● Cámara Hikrobot conectada`** y **`● PLC conectado (192.168.0.3)`**.

### Prueba 3 — Captura y análisis real de una prenda
1. Coloca la prenda por la **cara frontal** y pulsa **`Tomar foto frontal`**. Verifica que la imagen `4096 × 2160` se vea nítida y bien iluminada (no negra).
2. Voltea la prenda a la **cara posterior** y pulsa **`Tomar foto posterior`**.
3. Selecciona **Género** y **Talla**, y pulsa **`Disparar inspección`**.
4. Verifica:
   - La ventana **no se congela** y muestra el progreso (`Analizando cara frontal...` → `Analizando cara posterior...` → `Generando imágenes, reporte PDF y QR...`).
   - El tiempo en consola con RTX 5060 es de ~1–2 s por cara.
   - Al terminar, desaparece `Disparar inspección` y solo quedan **`Ver detalles`** y **`Nueva prenda`**.
   - Los contadores del lote (`Total`, `Aprobadas`, `Revisión`, `Rechazadas`) se actualizan automáticamente.

### Prueba 4 — Detalle, PDF, base de datos y limpieza
1. Pulsa **`Ver detalles`**: se abre la prenda con sus 4 pestañas (**Defectos**, **Medidas**, **Patrones y colores**, **Reporte PDF**).
2. En **Reporte PDF**, abre el PDF generado y confirma que muestra imágenes, tabla de medidas y dictamen.
3. Pulsa **`← Volver a inspección`**: verifica que la pantalla de inspección quedó **completamente limpia** (`En espera`, sin fotos viejas) lista para la siguiente prenda.
4. En la pantalla del **Lote**, pulsa el botón del reporte consolidado y verifica que genera el PDF del lote con los códigos QR de cada prenda.

### Prueba 5 — Comunicación con PLC y escaneo de QR
1. Tras una inspección con PLC conectado, confirma que no aparece ningún aviso de error de escritura al PLC (escribe en `DB1`, byte `0`, bit `0` = Aprobado, bit `1` = Rechazado).
2. Con un celular conectado al mismo Wi-Fi/red local, escanea el QR de la prenda (o abre `http://192.168.2.100:8765/reporte/prenda/<SERIAL>`): debe descargar/abrir el PDF de la prenda.
   - *Si el celular no abre el enlace:* permite el tráfico entrante en el **puerto TCP 8765** en el Firewall de Windows.
   - *Migración a dominio propio:* cambia `PUBLIC_REPORT_BASE_URL="AUTO_LOCAL"` por `PUBLIC_REPORT_BASE_URL="https://tudominio.com/reporte"` en `front/.env`.

---

## 7. Solución rápida de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| Al configurar IP del PLC se corta el Internet | Se puso Puerta de enlace o DNS en la IP `192.168.0.x` | Dejar **sin puerta de enlace** la IP `192.168.0.100` (Sección 3) |
| `Error PLC: TCP connection failed: timed out` | Falta la segunda IP `192.168.0.100` o cable desconectado | Verificar con `ipconfig` y `ping 192.168.0.3` |
| `SDK Hikrobot (MvImport) no disponible` | Falta instalar **Hikrobot MVS SDK** | Instalar MVS SDK o copiar `MvImport/` en la raíz de `Cawaysoft/` |
| Las fotos de Hikrobot salen negras/oscuras | Gamma/Exposición sin aplicar | Reconectar desde Configuración o pulsar **Ajustar parámetros** con `16667 / 3.0 / 0.45` |
| Análisis tarda ~10 s por cara | PyTorch está corriendo en CPU | Reinstalar PyTorch con `cu128` (Sección 2) |
| Error inesperado en la app | Revisar detalle técnico | Abrir `front/output/logs/cawaysoft.log` |
