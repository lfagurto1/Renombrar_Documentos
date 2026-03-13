import sys
from pathlib import Path
import re

def debug_dates_order(pdf_path):
    """Muestra todas las fechas en orden de aparición"""
    text = ""
    
    try:
        import pdfplumber
        print("Usando pdfplumber...")
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text += (page.extract_text() or "") + "\n"
    except Exception as e:
        print(f"Error: {e}")
        return
    
    print("\n" + "="*80)
    print("TODAS LAS FECHAS EN ORDEN DE APARICIÓN:")
    print("="*80)
    
    # Encontrar todas las fechas con su posición
    for match in re.finditer(r"\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}", text):
        pos = match.start()
        date = match.group()
        
        # Obtener contexto (100 caracteres antes y después)
        start = max(0, pos - 100)
        end = min(len(text), pos + len(date) + 100)
        context = text[start:end]
        
        print(f"\nPosición {pos}: {date}")
        print(f"Contexto: ...{context}...")
        print("-" * 80)
    
    print("\n" + "="*80)
    print("BÚSQUEDA DE 'FECHA DE VIGENCIA DE REGISTRO SANITARIO':")
    print("="*80)
    
    # Buscar el patrón específico
    pattern = r"Fecha\s+de\s+Vigencia\s+de\s+Registro\s+Sanitario\s*[:\.]?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})"
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    
    if match:
        print(f"✓ ENCONTRADO: {match.group(1)}")
        print(f"Posición: {match.start()}")
        
        # Mostrar contexto
        start = max(0, match.start() - 200)
        end = min(len(text), match.end() + 200)
        print(f"\nContexto completo:")
        print(text[start:end])
    else:
        print("✗ NO ENCONTRADO")
        
        # Buscar partes del patrón
        print("\nBuscando partes del patrón:")
        if re.search(r"Fecha\s+de\s+Vigencia", text, flags=re.IGNORECASE):
            print("  ✓ 'Fecha de Vigencia' encontrado")
        else:
            print("  ✗ 'Fecha de Vigencia' NO encontrado")
            
        if re.search(r"Registro\s+Sanitario", text, flags=re.IGNORECASE):
            print("  ✓ 'Registro Sanitario' encontrado")
        else:
            print("  ✗ 'Registro Sanitario' NO encontrado")
    
    print("\n" + "="*80)
    print("BÚSQUEDA DESPUÉS DE 'REINSCRIPCIONES':")
    print("="*80)
    
    match_reinsc = re.search(r"Reinscripciones", text, flags=re.IGNORECASE)
    if match_reinsc:
        print(f"✓ 'Reinscripciones' encontrado en posición {match_reinsc.start()}")
        text_after = text[match_reinsc.end():]
        
        print(f"\nTexto después de Reinscripciones (primeros 500 caracteres):")
        print(text_after[:500])
        
        # Buscar fecha de vigencia después de reinscripciones
        pattern = r"Fecha\s+de\s+Vigencia\s+de\s+Registro\s+Sanitario\s*[:\.]?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})"
        match = re.search(pattern, text_after, flags=re.IGNORECASE | re.DOTALL)
        
        if match:
            print(f"\n✓ Fecha de vigencia encontrada DESPUÉS de Reinscripciones: {match.group(1)}")
        else:
            print("\n✗ Fecha de vigencia NO encontrada después de Reinscripciones")
    else:
        print("✗ 'Reinscripciones' NO encontrado")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python debug_dates_order.py <ruta_al_pdf>")
    else:
        pdf_path = sys.argv[1]
        if not Path(pdf_path).exists():
            print(f"Error: El archivo {pdf_path} no existe")
        else:
            debug_dates_order(pdf_path)
