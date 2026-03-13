import sys
from pathlib import Path

# ========================================
# CONFIGURA AQUÍ LA RUTA DE TU PDF
# ========================================
RUTA_PDF = r"C:\Users\lfagurto\Desktop\tu_archivo.pdf"  # <-- CAMBIA ESTO
# ========================================

def extraer_texto_pdf(pdf_path):
    """Extrae y muestra el texto completo del PDF"""
    text = ""
    
    try:
        import pdfplumber
        print("Extrayendo texto del PDF...")
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
                    print(f"Página {i+1} extraída")
    except Exception as e:
        print(f"Error: {e}")
        return
    
    # Guardar en archivo
    output_path = Path(pdf_path).parent / "texto_extraido.txt"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)
    
    print(f"\n✓ Texto guardado en: {output_path}")
    
    # Buscar específicamente "Fecha de Vigencia"
    print("\n" + "="*80)
    print("LÍNEAS QUE CONTIENEN 'VIGENCIA':")
    print("="*80)
    
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if 'vigencia' in line.lower():
            print(f"\nLínea {i}: {line}")
            if i + 1 < len(lines):
                print(f"Línea {i+1}: {lines[i+1]}")
            if i + 2 < len(lines):
                print(f"Línea {i+2}: {lines[i+2]}")
    
    print("\n" + "="*80)
    print("PROCESO COMPLETADO")
    print("="*80)
    print(f"Abre el archivo: {output_path}")
    print("Busca la sección 'Fecha de Vigencia de Registro Sanitario'")
    print("Y copia esas líneas para ajustar el código")

if __name__ == "__main__":
    if not Path(RUTA_PDF).exists():
        print(f"ERROR: El archivo no existe: {RUTA_PDF}")
        print("\nPor favor edita el script y cambia la variable RUTA_PDF")
        print("con la ruta completa de tu archivo PDF")
    else:
        extraer_texto_pdf(RUTA_PDF)
        input("\nPresiona Enter para cerrar...")
