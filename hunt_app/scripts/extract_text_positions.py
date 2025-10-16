from docx import Document
import sys

"""
List paragraphs and table cell texts in a DOCX to help find where to insert placeholders.
Usage:
  python extract_text_positions.py path/to/template.docx
"""

def list_docx(path):
    doc = Document(path)
    idx = 0
    print('# Paragraphs')
    for i, p in enumerate(doc.paragraphs):
        text = p.text.strip()
        if text:
            print(f'P{i}: {text[:200]}')
            idx += 1
    print('\n# Tables (cells)')
    for t_i, table in enumerate(doc.tables):
        for r_i, row in enumerate(table.rows):
            for c_i, cell in enumerate(row.cells):
                text = cell.text.strip()
                if text:
                    print(f'T{t_i}_R{r_i}_C{c_i}: {text[:200]}')
                    idx += 1
    if idx == 0:
        print('No visible text found in document.')

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python extract_text_positions.py path/to/template.docx')
        sys.exit(1)
    list_docx(sys.argv[1])
