from docx import Document
import sys

if len(sys.argv) < 2:
    print('Usage: python debug_placeholder_chars.py path/to/docx')
    sys.exit(1)

doc = Document(sys.argv[1])
for i, p in enumerate(doc.paragraphs):
    text = p.text
    if not text.strip():
        continue
    if any(ph in text for ph in ['NAME','SECONDN','cNAME','cTHIRDN','CURRENTDATE','persDATE']):
        print(f'P{i}:')
        print('  text repr:', repr(text))
        print('  chars and codes:')
        for j, ch in enumerate(text):
            if ord(ch) > 127 or ch.isalpha() or ch.isspace() or ch.isdigit() or ch in '.,:;_-()№':
                print(f'    {j}: {ch!r} U+{ord(ch):04X}')
        print()
