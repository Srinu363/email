# Personalized Email Campaign System

A minimal, end-to-end email campaign application with CSV/Excel support and clean 3-step UI.

## Features
- CSV and Excel file upload (drag & drop)
- Personalized email composition with placeholders
- Real-time delivery tracking
- Simple 3-step UI with minimal buttons

## Quick Start
```bash
cd personalized_email_campaign
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## UI Flow
1. **Upload** - Drag & drop CSV or Excel file
2. **Compose** - Enter subject and body (use {{name}} and {{email}} placeholders)
3. **Results** - View delivery status with progress tracking

## Requirements
- Python 3.8+
- Gmail SMTP credentials (App Password for Gmail)
- pip packages: Flask, flask-cors, python-dotenv, openpyxl

## Files
- app.py - Flask backend
- csv_processor.py - CSV/Excel processor
- email_service.py - SMTP email service
- requirements.txt - Dependencies
- README.md - Documentation
