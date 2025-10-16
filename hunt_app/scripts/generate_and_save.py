import sys
from pathlib import Path
# ensure project path is importable
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import generate_docx, _prepare_form_data

# Sample form-like dict to simulate web form
form_like = {
    'name': 'Петр',
    'secondn': 'Петров',
    'thirdn': 'Иванович',
    'currentadress': 'г. Псков, ул. Примерная, д.2',
    'phone_number': '+7 900 000-00-00',
    'zone_number': 'Участок №2',
    'obSERIAL': 'ОБ34',
    'obNUMBER': '999888',
    'obDATE': '2019-05-12',
    'inn_number': '0987654321',
    'persDATE': '1975-03-20',
    'persSERIAL': '5600',
    'persNUMBER': '654321',
    'persADRESS': 'ОВД Псков',
    'cNAME': '',
    'cTHIRDN': '',
    'CURRENTDATE': '',
}

if __name__ == '__main__':
    data = _prepare_form_data(form_like)
    bio = generate_docx(data)
    surname = data.get('secondn') or 'no_surname'
    base = Path(__file__).resolve().parents[1] / f"{surname}-заявление.docx"
    out_path = base
    i = 2
    while out_path.exists():
        out_path = base.with_name(f"{surname}-заявление-{i}.docx")
        i += 1
    with open(out_path, 'wb') as f:
        f.write(bio.read())
    print('Saved:', out_path)
