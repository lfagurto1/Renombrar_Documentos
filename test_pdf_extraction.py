import sys
from pathlib import Path
import re

def test_pdf_extraction(pdf_path):
    """Prueba la extracción de texto del PDF"""
    text = ""
    
    # Intenta con pdfplumber primero
    try:
        import pdfplumber
        print("Usando pdfplumber...")
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text() or ""
                print(f"\n--- Página {i+1} ---")
                print(page_text)
                text += page_text + "\n"
    except Exception as e:
        print(f"Error con pdfplumber: {e}")
        
        # Intenta con pypdf
        try:
            from pypdf import PdfReader
            print("\nUsando pypdf...")
            reader = PdfReader(pdf_path)
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text() or ""
                print(f"\n--- Página {i+1} ---")
                print(page_text)
                text += page_text + "\n"
        except Exception as e2:
            print(f"Error con pypdf: {e2}")
            return
    
    print("\n" + "="*80)
    print("ANÁLISIS LÍNEA POR LÍNEA:")
    print("="*80)
    
    lines = text.split('\n')
    for i, line in enumerate(lines):
        line_lower = line.lower()
        if 'vigencia' in line_lower or ('fecha' in line_lower and 'registro' in line_lower):
            print(f"\nLínea {i}: '{line}'")
            print(f"  Repr: {repr(line)}")
            if i + 1 < len(lines):
                print(f"Línea {i+1}: '{lines[i+1]}'")
                print(f"  Repr: {repr(lines[i+1])}")
    
    print("\n" + "="*80)
    print("BÚSQUEDA DE FECHAS EN TODO EL TEXTO:")
    print("="*80)
    
    # Buscar todas las fechas
    date_pattern = r"([0-9]{1,2}\s*[/\-]\s*[0-9]{1,2}\s*[/\-]\s*[0-9]{2,4})"
    for match in re.finditer(date_pattern, text):
        print(f"Fecha encontrada: '{match.group(1)}' en posición {match.start()}")
    
    print("\n" + "="*80)
    print("BÚSQUEDA CON PATRONES ESPECÍFICOS:")
    print("="*80)
    
    # Probar diferentes variaciones
    test_patterns = [
        r"Fecha\s+de\s+Vigencia\s+de\s*Registro\s+Sanitario\s*:?\s*([0-9]{1,2}\s*[/\-]\s*[0-9]{1,2}\s*[/\-]\s*[0-9]{2,4})",
        r"Fecha\s+de\s+Vigencia\s+de\s*\n?\s*Registro\s+Sanitario\s*:?\s*([0-9]{1,2}\s*[/\-]\s*[0-9]{1,2}\s*[/\-]\s*[0-9]{2,4})",
        r"Vigencia.*?:?\s*([0-9]{1,2}\s*[/\-]\s*[0-9]{1,2}\s*[/\-]\s*[0-9]{2,4})",
    ]
    
    for i, pattern in enumerate(test_patterns):
        print(f"\nPatrón {i+1}: {pattern}")
        match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            print(f"  ✓ ENCONTRADO: '{match.group(1)}'")
        else:
            print(f"  ✗ No encontrado")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python test_pdf_extraction.py <ruta_al_pdf>")
        print("Ejemplo: python test_pdf_extraction.py C:\\Users\\tu_usuario\\Desktop\\documento.pdf")
    else:
        pdf_path = sys.argv[1]
        if not Path(pdf_path).exists():
            print(f"Error: El archivo {pdf_path} no existe")
        else:
            test_pdf_extraction(pdf_path)
