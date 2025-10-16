from docx import Document
from pathlib import Path

p = Path(__file__).resolve().parents[1]
# find files matching *-заявление.docx
files = list(p.glob('*-заявление.docx'))
if not files:
    print('No generated files found')
    raise SystemExit(1)

f = files[0]
print('Checking', f)
doc = Document(f)
for i, p in enumerate(doc.paragraphs):
    text = p.text
    if text.strip():
        print(f'P{i}: {repr(text)}')
        for r_i, run in enumerate(p.runs):
            if run.text.strip():
                print(f'  Run {r_i}: {repr(run.text)}')
        print()
