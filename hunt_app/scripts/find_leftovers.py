import zipfile
import sys
from pathlib import Path

PLACEHOLDERS = ['NAME','SECONDN','THIRDN','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTDATE','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS']
# also include ones from FIELD_MAP
PLACEHOLDERS = ['NAME','SECONDN','THIRDN','CURRENTADRESS','CURRENTDATE','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','CURRENTADRESS','PHONE_NUMBER','ZONE_NUMBER','obSERIAL','obNUMBER','obDATE','INN_NUMBER','persDATE','persSERIAL','persNUMBER','persADRESS','cNAME','cTHIRDN']

if len(sys.argv) < 2:
    # find latest generated file
    p = Path(__file__).resolve().parents[1]
    files = list(p.glob('*-заявление*.docx'))
    files = [f for f in files if not f.name.startswith('~$')]
    if not files:
        print('No generated files found')
        sys.exit(1)
    target = sorted(files, key=lambda f: f.stat().st_mtime, reverse=True)[0]
else:
    target = Path(sys.argv[1])

print('Scanning', target)
with zipfile.ZipFile(target, 'r') as z:
    found = False
    for name in z.namelist():
        if not name.endswith('.xml'):
            continue
        data = z.read(name).decode('utf-8', errors='ignore')
        for ph in PLACEHOLDERS:
            if ph in data:
                print(f'Found placeholder {ph} in {name}')
                found = True
    if not found:
        print('No placeholders found in XML parts.')
