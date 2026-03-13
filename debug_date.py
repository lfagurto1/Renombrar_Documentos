import sys
from pathlib import Path
import re
from datetime import datetime

def debug_date_parsing(pdf_path):
    """Depura la extracción y conversión de fecha"""
    text = ""
    
    try:
        import pdfplumber
        print("Usando pdfplumber...")
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text += (page.extract_text() or "") + "\n"
    except Exception as e:
        print(f"Error con pdfplumber: {e}")
        try:
            from pypdf import PdfReader
            print("Usando pypdf...")
            reader = PdfReader(pdf_path)
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
        except Exception as e2:
            print(f"Error con pypdf: {e2}")
            return
    
    print("\n" + "="*80)
    print("BÚSQUEDA DE FECHA DE VIGENCIA:")
    print("="*80)
    
    # Buscar línea por línea
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if re.search(r"Fecha\s+de\s+Vigencia", line, flags=re.IGNORECASE):
            print(f"\nLínea {i} encontrada: '{line}'")
            print(f"Repr: {repr(line)}")
            
            # Buscar fecha en las próximas 3 líneas
            for j in range(i, min(i + 3, len(lines))):
                date_match = re.search(r"([0-9]{1,2}\s*[/\-]\s*[0-9]{1,2}\s*[/\-]\s*[0-9]{2,4})", lines[j])
                if date_match:
                    raw_date = date_match.group(1)
                    print(f"\n✓ Fecha capturada en línea {j}: '{raw_date}'")
                    print(f"  Repr: {repr(raw_date)}")
                    
                    # Limpiar espacios
                    clean_date = re.sub(r"\s+", "", raw_date)
                    print(f"  Fecha limpia: '{clean_date}'")
                    
                    # Probar conversión
                    print("\n  Probando conversión:")
                    test_formats = [
                        "%d/%m/%Y",
                        "%d-%m-%Y",
                        "%d/%m/%y",
                        "%d-%m-%y",
                    ]
                    
                    for fmt in test_formats:
                        try:
                            dt = datetime.strptime(clean_date, fmt)
                            print(f"    {fmt} → {dt} (año: {dt.year})")
                            
                            if dt.year < 2000:
                                year_fixed = 2000 + (dt.year % 100)
                                dt_fixed = dt.replace(year=year_fixed)
                                print(f"      Corregido a: {dt_fixed} (año: {dt_fixed.year})")
                                print(f"      Formato final: {dt_fixed.strftime('%d-%m-%Y')}")
                        except ValueError as e:
                            print(f"    {fmt} → No coincide")
                    
                    break

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python debug_date.py <ruta_al_pdf>")
    else:
        pdf_path = sys.argv[1]
        if not Path(pdf_path).exists():
            print(f"Error: El archivo {pdf_path} no existe")
        else:
            debug_date_parsing(pdf_path)
