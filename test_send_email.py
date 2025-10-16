from dotenv import load_dotenv
import os
import smtplib
from email.message import EmailMessage

# load .env from project root
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

smtp_host = os.getenv('SMTP_HOST')
smtp_port = int(os.getenv('SMTP_PORT', '587'))
smtp_user = os.getenv('SMTP_USER')
smtp_pass = os.getenv('SMTP_PASS')
mail_to = os.getenv('MAIL_TO')

print('Using SMTP host:', smtp_host)

if not smtp_host or not smtp_user or not smtp_pass or not mail_to:
    raise SystemExit('Missing SMTP configuration in .env')

msg = EmailMessage()
msg['Subject'] = 'Тестовое письмо от локального приложения'
msg['From'] = smtp_user
msg['To'] = mail_to
msg.set_content('Это тестовое письмо. Если оно дошло — SMTP настроен корректно.')

attachment_bytes = b'This is a test attachment.\nSent by automated test.'
msg.add_attachment(attachment_bytes, maintype='text', subtype='plain', filename='test-attachment.txt')

try:
    with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as s:
        s.set_debuglevel(1)
        s.starttls()
        s.login(smtp_user, smtp_pass)
        s.send_message(msg)
    print('Email sent successfully to', mail_to)
except Exception as e:
    print('Failed to send email:', e)
    raise
