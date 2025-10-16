from docx import Document
import json
import sys
import argparse

"""
Apply simple text -> placeholder replacements in a DOCX and save result.
Usage:
  python insert_placeholders.py --template in.docx --out out.docx --map replacements.json

replacements.json example:
{
  "ФИО": "APPLICANT_NAME",
  "Дата рождения": "BIRTH_DATE",
  "________________": "APPLICANT_NAME"
}

This script does exact text replacement on paragraph.text and cell.text (which replaces runs).
"""


def apply_replacements(template_path, out_path, mapping):
    doc = Document(template_path)

    def replace_in_paragraph(paragraph):
        for old, new in mapping.items():
            if old in paragraph.text:
                paragraph.text = paragraph.text.replace(old, new)

    for paragraph in doc.paragraphs:
        replace_in_paragraph(paragraph)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    replace_in_paragraph(paragraph)

    doc.save(out_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--template', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--map', required=True, help='JSON file with replacements')
    args = parser.parse_args()

    with open(args.map, 'r', encoding='utf-8') as f:
        mapping = json.load(f)

    apply_replacements(args.template, args.out, mapping)
    print(f'Saved new template to {args.out}')
