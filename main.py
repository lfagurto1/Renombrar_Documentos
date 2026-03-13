from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from pathlib import Path
import os
import re
import shutil
from datetime import datetime
from typing import Optional
import tkinter as tk
from tkinter import filedialog

app = FastAPI(title="Renombrador de documentos")

# =========================
# CONFIGURACIÓN DE SEGURIDAD
# =========================
MAX_FILE_SIZE_MB = 25
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

# Opcional: restringe el guardado a una carpeta base.
# Ejemplo Windows: C:/Users/lfagurto/OneDrive - FARMAMIA CIA LTDA/Documentos_Renombrados
# Si no quieres restringir, déjalo vacío.
ALLOWED_BASE_DIR = os.getenv("ALLOWED_BASE_DIR", "").strip()

ALLOWED_EXTENSIONS = {
    ".xlsx", ".xls", ".csv",          # Excel / datos
    ".pdf",                              # PDF
    ".docx", ".doc",                   # Word
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"  # Imágenes
}


def sanitize_code(value: str) -> str:
    value = (value or "").strip().upper()
    value = re.sub(r"\s+", "_", value)
    value = re.sub(r"[^A-Z0-9_-]", "", value)
    return value[:80]


def sanitize_filename_stem(value: str) -> str:
    value = (value or "").strip().upper()
    value = re.sub(r"\s+", "_", value)
    value = re.sub(r"[^A-Z0-9_.-]", "", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value[:180]


def ensure_safe_target_dir(folder: str) -> Path:
    if not folder or not folder.strip():
        raise HTTPException(status_code=400, detail="Debes indicar una carpeta de destino.")

    target = Path(folder).expanduser().resolve()

    if ALLOWED_BASE_DIR:
        base = Path(ALLOWED_BASE_DIR).expanduser().resolve()
        try:
            target.relative_to(base)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"La carpeta de destino debe estar dentro de: {base}"
            )

    target.mkdir(parents=True, exist_ok=True)
    return target


def unique_path(directory: Path, filename: str) -> Path:
    candidate = directory / filename
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        alt = directory / f"{stem}_{counter}{suffix}"
        if not alt.exists():
            return alt
        counter += 1


def normalize_date_for_filename(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return "SIN_FECHA"

    raw = raw.replace("\u00a0", "").replace("\xa0", "").strip()
    raw = re.sub(r"\s+", "", raw)
    
    # Contar dígitos en cada parte de la fecha
    parts = re.split(r"[/\-]", raw)
    
    if len(parts) == 3:
        day, month, year = parts
        
        # Si el año tiene 4 dígitos, usarlo directamente
        if len(year) == 4:
            try:
                # Validar y formatear
                dt = datetime(int(year), int(month), int(day))
                return dt.strftime("%d-%m-%Y")
            except:
                pass
        
        # Si el año tiene 2 dígitos, siempre usar 2000+
        elif len(year) == 2:
            try:
                year_full = 2000 + int(year)
                dt = datetime(year_full, int(month), int(day))
                return dt.strftime("%d-%m-%Y")
            except:
                pass
    
    # Fallback: intentar con strptime
    patterns = [
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
    ]
    
    for fmt in patterns:
        try:
            dt = datetime.strptime(raw, fmt)
            return dt.strftime("%d-%m-%Y")
        except ValueError:
            pass

    return "SIN_FECHA"


def extract_pdf_metadata(file_path: Path) -> tuple[str, str, bool]:
    """
    Busca en el PDF:
    1) CERTIFICADO DE REGISTRO SANITARIO No. <numero>
    2) Fecha de Vigencia de Registro Sanitario: <fecha>
    3) Si contiene "Indicaciones"
    
    Retorna: (rs_number, fecha_vigencia, es_inserto)
    """
    texto_completo = ""
    try:
        import pdfplumber
        with pdfplumber.open(str(file_path)) as pdf:
            for pagina in pdf.pages:
                texto_completo += pagina.extract_text()
    except Exception:
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            for page in reader.pages:
                texto_completo += page.extract_text()
        except Exception:
            texto_completo = ""

    if not texto_completo.strip():
        return "SIN_RS", "SIN_FECHA", False

    # Verificar si es un inserto (contiene "Indicaciones")
    es_inserto = bool(re.search(r"Indicaciones", texto_completo, flags=re.IGNORECASE))
    
    if es_inserto:
        return "", "", True

    # Buscar número de RS
    rs_value = "SIN_RS"
    rs_patterns = [
        r"CERTIFICADO\s+DE\s+REGISTRO\s+SANITARIO\s+No\.?\s*:?\s*([0-9][0-9.\-/]*[0-9])",
        r"REGISTRO\s+SANITARIO\s+No\.?\s*:?\s*([0-9][0-9.\-/]*[0-9])"
    ]
    
    for pattern in rs_patterns:
        match = re.search(pattern, texto_completo, flags=re.IGNORECASE)
        if match:
            raw = match.group(1).strip()
            rs_value = raw.replace(" ", "") or "SIN_RS"
            break
    
    # Buscar fecha de vigencia
    # El texto está: "Fecha de Emisión Fecha de Vigencia de\nde Registro Sanitario : 23/03/2012 Registro Sanitario : 23/03/2027"
    # Hay DOS "Registro Sanitario :" después de "Fecha de Vigencia de", necesitamos el SEGUNDO
    vig_value = "SIN_FECHA"
    
    # Buscar "Fecha de Vigencia de" y luego buscar TODAS las fechas "Registro Sanitario :"
    match_vigencia = re.search(r"Fecha\s+de\s+Vigencia\s+de", texto_completo, flags=re.IGNORECASE)
    
    if match_vigencia:
        # Extraer el texto después de "Fecha de Vigencia de"
        texto_despues = texto_completo[match_vigencia.end():]
        
        # Buscar TODAS las ocurrencias de "Registro Sanitario :" seguido de una fecha
        matches = list(re.finditer(r"Registro\s+Sanitario\s*:\s*(\d{2}/\d{2}/\d{4})", texto_despues))
        
        # Si hay al menos 2 ocurrencias, tomar la segunda (la de vigencia)
        # Si solo hay 1, tomar esa
        if len(matches) >= 2:
            fecha_vigencia = matches[1].group(1)  # Segunda ocurrencia
            vig_value = normalize_date_for_filename(fecha_vigencia)
        elif len(matches) == 1:
            fecha_vigencia = matches[0].group(1)  # Única ocurrencia
            vig_value = normalize_date_for_filename(fecha_vigencia)

    return rs_value, vig_value, False


def build_new_filename(base_code: str, extension: str, saved_temp_path: Path) -> str:
    ext = extension.lower()
    code = sanitize_code(base_code)

    if not code:
        raise HTTPException(status_code=400, detail="El código es obligatorio.")

    if ext in {".xlsx", ".xls", ".csv", ".docx", ".doc"}:
        new_stem = f"{code}_FICHA"
    elif ext == ".pdf":
        rs_number, vig_date, es_inserto = extract_pdf_metadata(saved_temp_path)
        if es_inserto:
            new_stem = f"{code}_INSERTO"
        else:
            new_stem = f"{code}_RS_{rs_number}_{vig_date}"
    elif ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
        new_stem = f"{code}_FOTO"
    else:
        raise HTTPException(status_code=400, detail=f"Tipo de archivo no permitido: {ext}")

    return f"{sanitize_filename_stem(new_stem)}{ext}"


@app.post("/pick-folder")
async def pick_folder():
    """
    Abre un selector nativo de carpetas en la misma máquina donde corre la app.
    Solo funciona correctamente si la aplicación se ejecuta localmente con interfaz gráfica.
    """
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(title="Selecciona la carpeta de destino")
        root.destroy()

        if not selected:
            return JSONResponse({"selected": ""})

        return JSONResponse({"selected": selected})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"No se pudo abrir el selector de carpetas: {str(e)}")


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    html = """
<!doctype html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Renombrador de Documentos</title>
  <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="min-h-screen bg-slate-950 text-slate-100">
  <div class="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
    <div class="mb-8 rounded-3xl border border-slate-800 bg-slate-900/80 p-6 shadow-2xl">
      <div class="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <p class="text-sm font-semibold uppercase tracking-[0.2em] text-cyan-400">Automatización documental</p>
          <h1 class="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Renombrador seguro de archivos</h1>
          <p class="mt-3 max-w-3xl text-sm text-slate-300 sm:text-base">
            Sube Excel, Word, PDF e imágenes. El sistema renombra los archivos según la regla definida,
            extrae el número de registro sanitario y la fecha de vigencia desde el PDF cuando estén disponibles,
            y guarda los documentos en la carpeta de destino que indiques.
          </p>
        </div>
        <div class="rounded-2xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-sm text-cyan-200">
          <div class="font-semibold">Reglas activas</div>
          <div class="mt-1">Excel / Word → CODIGO_FICHA</div>
          <div>PDF → CODIGO_RS_NUMERO_FECHA</div>
          <div>Imagen → CODIGO_FOTO</div>
        </div>
      </div>
    </div>

    <div class="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
      <section class="rounded-3xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
        <h2 class="text-xl font-semibold">Cargar archivos</h2>
        <p class="mt-2 text-sm text-slate-400">Puedes subir varios archivos al mismo tiempo. El código se aplicará a todos los archivos de esta carga.</p>

        <form id="uploadForm" class="mt-6 space-y-5">
          <div>
            <label for="codigo" class="mb-2 block text-sm font-medium text-slate-200">Código base</label>
            <input id="codigo" name="codigo" type="text" required placeholder="Ejemplo: 12345"
              class="w-full rounded-2xl border border-slate-700 bg-slate-950 px-4 py-3 text-slate-100 outline-none ring-0 placeholder:text-slate-500 focus:border-cyan-400" />
          </div>

          <div>
            <label for="destino" class="mb-2 block text-sm font-medium text-slate-200">Carpeta de destino</label>
            <div class="flex flex-col gap-3 sm:flex-row">
              <input id="destino" name="destino" type="text" required placeholder="Haz clic en Escoger para seleccionar una carpeta"
                class="w-full rounded-2xl border border-slate-700 bg-slate-950 px-4 py-3 text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400" />
              <button id="pickFolderBtn" type="button"
                class="inline-flex shrink-0 items-center justify-center rounded-2xl border border-cyan-400/40 bg-cyan-500/10 px-5 py-3 text-sm font-semibold text-cyan-200 transition hover:bg-cyan-500/20 hover:text-cyan-100">
                Escoger
              </button>
            </div>
            <p class="mt-2 text-xs text-slate-500">El botón Escoger abre el selector nativo de carpetas de Windows en la misma máquina donde se está ejecutando esta aplicación.</p>
          </div>

          <div>
            <label for="files" class="mb-2 block text-sm font-medium text-slate-200">Archivos</label>
            <input id="files" name="files" type="file" multiple required
              class="block w-full rounded-2xl border border-dashed border-slate-700 bg-slate-950 px-4 py-6 text-sm text-slate-300 file:mr-4 file:rounded-xl file:border-0 file:bg-cyan-500 file:px-4 file:py-2 file:font-medium file:text-slate-950 hover:file:bg-cyan-400" />
            <p class="mt-2 text-xs text-slate-500">Permitidos: xlsx, xls, csv, pdf, docx, doc, png, jpg, jpeg, webp, bmp, tif, tiff.</p>
          </div>

          <button type="submit"
            class="inline-flex w-full items-center justify-center rounded-2xl bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-60">
            Procesar y guardar
          </button>
        </form>
      </section>

      <aside class="rounded-3xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
        <h2 class="text-xl font-semibold">Seguridad aplicada</h2>
        <ul class="mt-4 space-y-3 text-sm text-slate-300">
          <li class="rounded-2xl border border-slate-800 bg-slate-950 p-3">Validación estricta de extensiones permitidas.</li>
          <li class="rounded-2xl border border-slate-800 bg-slate-950 p-3">Sanitización del código y del nombre final del archivo.</li>
          <li class="rounded-2xl border border-slate-800 bg-slate-950 p-3">Control de tamaño máximo por archivo.</li>
          <li class="rounded-2xl border border-slate-800 bg-slate-950 p-3">Protección contra colisiones de nombre mediante sufijos incrementales.</li>
          <li class="rounded-2xl border border-slate-800 bg-slate-950 p-3">Restricción opcional a una carpeta base con variable de entorno.</li>
        </ul>

        <div class="mt-6 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-100">
          <div class="font-semibold">Importante</div>
          <p class="mt-2">
            Si el PDF es una imagen escaneada sin texto embebido, la extracción del número y la fecha puede fallar.
            En ese caso el archivo se guardará con <span class="font-semibold">SIN_RS</span> y <span class="font-semibold">SIN_FECHA</span>.
          </p>
        </div>
      </aside>
    </div>

    <section class="mt-6 rounded-3xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
      <div class="flex items-center justify-between gap-3">
        <h2 class="text-xl font-semibold">Resultado</h2>
        <div id="status" class="text-sm text-slate-400"></div>
      </div>
      <div id="result" class="mt-4 overflow-x-auto"></div>
    </section>
  </div>

  <script>
    const form = document.getElementById('uploadForm');
    const result = document.getElementById('result');
    const status = document.getElementById('status');
    const pickFolderBtn = document.getElementById('pickFolderBtn');

    pickFolderBtn.addEventListener('click', async () => {
      status.textContent = 'Abriendo selector de carpetas...';
      try {
        const res = await fetch('/pick-folder', { method: 'POST' });
        const data = await res.json();

        if (!res.ok) {
          throw new Error(data.detail || 'No se pudo abrir el selector de carpetas.');
        }

        if (data.selected) {
          document.getElementById('destino').value = data.selected;
          status.textContent = 'Carpeta seleccionada';
        } else {
          status.textContent = 'Selección cancelada';
        }
      } catch (error) {
        status.textContent = 'Error';
        result.innerHTML = `<div class="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">${error.message}</div>`;
      }
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      result.innerHTML = '';
      status.textContent = 'Procesando...';

      const formData = new FormData();
      formData.append('codigo', document.getElementById('codigo').value);
      formData.append('destino', document.getElementById('destino').value);

      const filesInput = document.getElementById('files');
      for (const file of filesInput.files) {
        formData.append('files', file);
      }

      try {
        const res = await fetch('/upload', { method: 'POST', body: formData });
        const data = await res.json();

        if (!res.ok) {
          throw new Error(data.detail || 'Error al procesar la carga.');
        }

        status.textContent = 'Proceso finalizado';

        if (!data.files || !data.files.length) {
          result.innerHTML = '<div class="rounded-2xl border border-slate-800 bg-slate-950 p-4 text-sm text-slate-300">No se procesaron archivos.</div>';
          return;
        }

        const rows = data.files.map(item => `
          <tr class="border-b border-slate-800">
            <td class="px-4 py-3 text-slate-300">${item.original_name}</td>
            <td class="px-4 py-3 font-medium text-cyan-300">${item.saved_as}</td>
            <td class="px-4 py-3 text-slate-400">${item.saved_to}</td>
            <td class="px-4 py-3 ${item.status === 'ok' ? 'text-emerald-300' : 'text-rose-300'}">${item.status}</td>
          </tr>
        `).join('');

        result.innerHTML = `
          <div class="overflow-hidden rounded-2xl border border-slate-800">
            <table class="min-w-full divide-y divide-slate-800 text-sm">
              <thead class="bg-slate-950 text-left text-slate-300">
                <tr>
                  <th class="px-4 py-3 font-semibold">Archivo original</th>
                  <th class="px-4 py-3 font-semibold">Guardado como</th>
                  <th class="px-4 py-3 font-semibold">Carpeta</th>
                  <th class="px-4 py-3 font-semibold">Estado</th>
                </tr>
              </thead>
              <tbody class="bg-slate-900">${rows}</tbody>
            </table>
          </div>
        `;
      } catch (error) {
        status.textContent = 'Error';
        result.innerHTML = `<div class="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">${error.message}</div>`;
      }
    });
  </script>
</body>
</html>
    """
    return HTMLResponse(content=html)


@app.post("/upload")
async def upload_files(
    request: Request,
    codigo: str = Form(...),
    destino: str = Form(...),
    files: list[UploadFile] = File(...),
):
    if not files:
        raise HTTPException(status_code=400, detail="No se recibieron archivos.")

    safe_code = sanitize_code(codigo)
    if not safe_code:
        raise HTTPException(status_code=400, detail="El código ingresado no es válido.")

    target_dir = ensure_safe_target_dir(destino)
    temp_dir = target_dir / "_tmp_processing"
    temp_dir.mkdir(parents=True, exist_ok=True)

    results = []

    for uploaded in files:
        original_name = uploaded.filename or "archivo_sin_nombre"
        ext = Path(original_name).suffix.lower()

        if ext not in ALLOWED_EXTENSIONS:
            results.append({
                "original_name": original_name,
                "saved_as": "-",
                "saved_to": str(target_dir),
                "status": f"extensión no permitida ({ext})"
            })
            continue

        temp_path = temp_dir / f"temp_{datetime.now().strftime('%Y%m%d%H%M%S%f')}{ext}"

        size = 0
        try:
            with temp_path.open("wb") as buffer:
                while True:
                    chunk = await uploaded.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > MAX_FILE_SIZE_BYTES:
                        raise HTTPException(
                            status_code=400,
                            detail=f"El archivo '{original_name}' supera el máximo permitido de {MAX_FILE_SIZE_MB} MB."
                        )
                    buffer.write(chunk)

            new_filename = build_new_filename(safe_code, ext, temp_path)
            final_path = unique_path(target_dir, new_filename)
            shutil.move(str(temp_path), str(final_path))

            results.append({
                "original_name": original_name,
                "saved_as": final_path.name,
                "saved_to": str(final_path.parent),
                "status": "ok"
            })
        except HTTPException:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            raise
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            results.append({
                "original_name": original_name,
                "saved_as": "-",
                "saved_to": str(target_dir),
                "status": f"error: {str(e)}"
            })
        finally:
            await uploaded.close()

    try:
        temp_dir.rmdir()
    except OSError:
        pass

    return JSONResponse({"files": results})


# =========================
# EJECUCIÓN LOCAL
# =========================
# 1) pip install fastapi uvicorn python-multipart pdfplumber pypdf
# 2) uvicorn main:app --reload
# 3) Abrir en navegador: http://127.0.0.1:8000
#
# Seguridad recomendada adicional para producción:
# - Ejecutar detrás de Nginx o IIS con HTTPS.
# - Autenticación de usuarios.
# - Antivirus / escaneo de malware.
# - Logs de auditoría.
# - Restricción estricta de ALLOWED_BASE_DIR.
# - Límites de rate limit y CSRF si publicas la app.
