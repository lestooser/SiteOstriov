Hunt App

A small Flask app to generate hunting application documents (DOCX) from a template and send them by email.

Structure:
- app.py - Flask app
- templates/ - HTML templates
- static/ - static files (CSS)
- templates_docx/ - contains the DOCX template file
- requirements.txt - Python dependencies

Quick start:
1. Create and activate a virtualenv:
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
2. Install dependencies:
   pip install -r requirements.txt
3. Run app:
   $env:FLASK_APP="app.py"; flask run

Note: Configure SMTP settings via environment variables: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, MAIL_TO
   You can also set TEMPLATE_DOCX_PATH to point to an external DOCX template.

Helper script:
- `scripts\copy_template.ps1` - copy your existing DOCX template into the project templates folder (or set TEMPLATE_DOCX_PATH to the original file path).

Utilities to help add placeholders to your DOCX template:

- `scripts\extract_text_positions.py` - prints visible paragraph and table cell texts from a DOCX so you can see where to put placeholders.
   Usage:
   ```powershell
   python .\scripts\extract_text_positions.py .\templates_docx\"Заявление для люб. и спорт охоты (Толмачев).docx"
   ```

- `scripts\insert_placeholders.py` - apply simple text->placeholder replacements (exact matches) and write a new DOCX template.
   Example `replacements.json`:
   ```json
   {
      "ФИО": "APPLICANT_NAME",
      "Дата рождения": "BIRTH_DATE",
      "Серия паспорта": "PASSPORT_SERIES"
   }
   ```
   Usage:
   ```powershell
   python .\scripts\insert_placeholders.py --template .\templates_docx\"Заявление для люб. и спорт охоты (Толмачев).docx" --out .\templates_docx\zayavlenie_template.docx --map replacements.json
   ```
