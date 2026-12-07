import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).with_name('.env'))

class Config:
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'dev-only-change-this-secret-before-deployment')
    DB = dict(
        host=os.getenv('DB_HOST') or os.getenv('MYSQLHOST', 'localhost'),
        port=int(os.getenv('DB_PORT') or os.getenv('MYSQLPORT', '3306')),
        user=os.getenv('DB_USER') or os.getenv('MYSQLUSER', 'root'),
        password=os.getenv('DB_PASSWORD') or os.getenv('MYSQLPASSWORD', ''),
        database=os.getenv('DB_NAME') or os.getenv('MYSQLDATABASE', 'mindcare_db'),
        charset='utf8mb4',
    )
    CARETAKER_USERNAME = os.getenv('CARETAKER_USERNAME','caretaker')
    CARETAKER_PASSWORD = os.getenv('CARETAKER_PASSWORD','ChangeMe123!')
    # SMTP is required for both caretaker and patient email-OTP sign-in.
    SMTP_HOST = os.getenv('SMTP_HOST', '').strip()
    SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
    SMTP_USER = os.getenv('SMTP_USER', '').strip()
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
    SMTP_FROM = os.getenv('SMTP_FROM', '').strip()
    # HTTPS email API (Brevo) for cloud hosts like Railway that block outbound SMTP
    BREVO_API_KEY = os.getenv('BREVO_API_KEY', '').strip()
    BREVO_SENDER_EMAIL = os.getenv('BREVO_SENDER_EMAIL', '').strip()
    BREVO_SENDER_NAME = os.getenv('BREVO_SENDER_NAME', 'CareVoice MindCare').strip() or 'CareVoice MindCare'
    OTP_MINUTES = max(2, min(15, int(os.getenv('OTP_MINUTES', '5'))))
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024
