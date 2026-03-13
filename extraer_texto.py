import sys
from pathlib import Path

def extraer_texto_pdf(pdf_path):
    """Extrae y muestra el texto completo del PDF"""
    text = ""
    
    try:
        import pdfplumber
        print("Usando pdfplumber...")
        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
                    print(f"\n{'='*80}")
                    print(f"PÁGINA {i+1}")
                    print('='*80)
                    print(page_text)
    except Exception as e:
        print(f"Error: {e}")
        return
    
    # Guardar en archivo
    output_path = Path(pdf_path).parent / "texto_extraido.txt"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)
    
    print(f"\n\n{'='*80}")
    print(f"Texto guardado en: {output_path}")
    print('='*80)
    
    # Buscar específicamente "Fecha de Vigencia"
    print("\n\nBUSCANDO 'Fecha de Vigencia':")
    print('='*80)
    
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if 'vigencia' in line.lower():
            print(f"\nLínea {i}: {line}")
            if i + 1 < len(lines):
                print(f"Línea {i+1}: {lines[i+1]}")
            if i + 2 < len(lines):
                print(f"Línea {i+2}: {lines[i+2]}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python extraer_texto.py <ruta_al_pdf>")
        print('Ejemplo: python extraer_texto.py "C:\\Users\\tu_usuario\\Desktop\\documento.pdf"')
    else:
        pdf_path = sys.argv[1]
        if not Path(pdf_path).exists():
            print(f"Error: El archivo {pdf_path} no existe")
        else:
            extraer_texto_pdf(pdf_path)
