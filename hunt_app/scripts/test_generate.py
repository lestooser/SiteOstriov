from app import generate_docx

sample = {
    'name': 'Иван',
    'secondn': 'Иванов',
    'thirdn': 'И.',
    'currentadress': 'г. Псков, ул. Примерная, д.1',
    'phone_number': '+7 912 345-67-89',
    'zone_number': 'Участок №2',
    'obSERIAL': 'ОБ12',
    'obNUMBER': '345678',
    'obDATE': '2020-06-01',
    'inn_number': '1234567890',
    'persDATE': '1980-01-01',
    'persSERIAL': '4510',
    'persNUMBER': '123456',
    'persADRESS': 'ОВД Псков',
    'cNAME': 'И',
    'cTHIRDN': 'И',
    'CURRENTDATE': '08 октября 2025 года',
}

if __name__ == '__main__':
    bio = generate_docx(sample)
    with open('zayavlenie_test.docx', 'wb') as f:
        f.write(bio.read())
    print('zayavlenie_test.docx generated in current folder')
