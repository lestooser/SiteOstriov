from docx import Document
import sys

if len(sys.argv) < 2:
    print('Usage: python inspect_runs.py path/to/docx')
    sys.exit(1)

doc = Document(sys.argv[1])
for i, p in enumerate(doc.paragraphs):
    text = p.text
    if any(ph in text for ph in ['SECONDN','cNAME','cTHIRDN','CURRENTDATE','persDATE','persSERIAL','persNUMBER']):
        print(f'Paragraph {i}: {repr(text)}')
        for r_i, run in enumerate(p.runs):
            print(f'  Run {r_i}: {repr(run.text)}')
        print()
