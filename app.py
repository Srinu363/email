"""
Flask Application - Personalized Email Campaign System
Main application with routes for file upload, email sending, and campaign tracking.
Supports both CSV and Excel file uploads.
"""

import os
import csv
import smtplib
import json
from datetime import datetime
from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from csv_processor import CSVProcessor, FileProcessor
from email_service import EmailService

load_dotenv()

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB max file size

# Enable CORS for local development
CORS(app)

# Initialize email service
email_service = EmailService()

# In-memory campaign storage
campaigns = {}
campaign_id_counter = 0


def generate_campaign_id():
    """Generate unique campaign ID."""
    global campaign_id_counter
    campaign_id_counter += 1
    return f"campaign_{campaign_id_counter}_{int(datetime.now().timestamp())}"


@app.errorhandler(413)
def request_entity_too_large(error):
    """Return JSON error when uploaded file exceeds MAX_CONTENT_LENGTH."""
    return jsonify({
        'success': False,
        'error': 'File too large. Maximum size is 10MB.'
    }), 413


@app.route('/')
def index():
    """Serve the main dashboard."""
    return render_template('index.html')


@app.route('/api/upload', methods=['POST'])
def upload_csv():
    """Handle CSV/Excel file upload and validation."""
    if 'file' not in request.files:
        return jsonify({
            'success': False,
            'error': 'No file provided'
        }), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({
            'success': False,
            'error': 'No file selected'
        }), 400
    
    # Check file extension
    filename = file.filename
    ext = os.path.splitext(filename.lower())[1]
    supported_extensions = ['.csv', '.xls', '.xlsx', '.xlsm', '.xltx', '.xltm']
    
    if ext not in supported_extensions:
        return jsonify({
            'success': False,
            'error': 'Invalid file type. Please upload a CSV or Excel file (.csv, .xls, .xlsx)'
        }), 400
    
    try:
        # Save file temporarily
        upload_dir = os.path.join(app.root_path, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename_clean = f"upload_{timestamp}{ext}"
        filepath = os.path.join(upload_dir, filename_clean)
        
        file.save(filepath)
        
        # Process file
        processor = CSVProcessor(file_path=filepath)
        
        if processor.validate_and_process():
            recipients = processor.get_recipients()
            file_type = processor.get_file_type() or 'csv'
            
            return jsonify({
                'success': True,
                'recipients': recipients,
                'total': len(recipients),
                'warnings': processor.get_warnings(),
                'campaign_id': generate_campaign_id(),
                'file_type': file_type
            })
        else:
            return jsonify({
                'success': False,
                'errors': processor.get_errors(),
                'warnings': processor.get_warnings()
            }), 400
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500


@app.route('/api/send', methods=['POST'])
def send_campaign():
    """Send email campaign."""
    data = request.get_json()
    
    if not data:
        return jsonify({
            'success': False,
            'error': 'No data provided'
        }), 400
    
    recipients = data.get('recipients', [])
    subject = data.get('subject', '')
    body = data.get('body', '')
    campaign_id = data.get('campaign_id', '')
    is_html = data.get('is_html', False)
    
    # Validate input
    if not recipients:
        return jsonify({
            'success': False,
            'error': 'No recipients provided'
        }), 400
    
    if not subject:
        return jsonify({
            'success': False,
            'error': 'Subject is required'
        }), 400
    
    if not body:
        return jsonify({
            'success': False,
            'error': 'Email body is required'
        }), 400
    
    # Validate each recipient
    for i, r in enumerate(recipients):
        if 'name' not in r or 'email' not in r:
            return jsonify({
                'success': False,
                'error': f'Recipient {i+1} missing name or email'
            }), 400
    
    try:
        # Create campaign record
        campaign = {
            'id': campaign_id or generate_campaign_id(),
            'created_at': datetime.now().isoformat(),
            'recipients': recipients,
            'subject': subject,
            'body': body,
            'is_html': is_html,
            'results': []
        }
        
        campaigns[campaign['id']] = campaign
        
        # Define progress callback
        def progress_update(current_index, recipient, status, result=None):
            """Update campaign progress."""
            if campaign['id'] in campaigns:
                campaigns[campaign['id']]['progress'] = {
                    'current_index': current_index,
                    'total': len(recipients),
                    'current_recipient': recipient,
                    'status': status
                }
        
        # Send campaign
        send_result = email_service.send_campaign(
            recipients, subject, body, is_html,
            progress_callback=progress_update
        )
        
        # Update campaign with results
        campaign['results'] = send_result['results']
        campaign['summary'] = send_result['summary']
        campaign['completed_at'] = send_result['timestamp']
        campaign['status'] = 'completed'
        
        return jsonify({
            'success': True,
            'campaign_id': campaign['id'],
            'summary': send_result['summary'],
            'results': [
                {
                    'recipient': r['recipient'],
                    'success': r['success'],
                    'message': r['message']
                }
                for r in send_result['results']
            ]
        })
    
    except smtplib.SMTPAuthenticationError:
        return jsonify({
            'success': False,
            'error': 'SMTP authentication failed. Please check your credentials.'
        }), 500
    except smtplib.SMTPException as e:
        return jsonify({
            'success': False,
            'error': f'SMTP error: {str(e)}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500


@app.route('/api/campaign/<campaign_id>')
def get_campaign(campaign_id):
    """Get campaign details."""
    if campaign_id not in campaigns:
        return jsonify({
            'success': False,
            'error': 'Campaign not found'
        }), 404
    
    return jsonify({
        'success': True,
        'campaign': campaigns[campaign_id]
    })


@app.route('/api/history')
def get_history():
    """Get email sending history."""
    stats = email_service.get_stats()
    return jsonify({
        'success': True,
        'stats': stats
    })


@app.route('/api/stats')
def get_stats():
    """Get campaign statistics."""
    total_recipients = sum(
        len(c.get('recipients', [])) 
        for c in campaigns.values()
    )
    total_sent = sum(
        c.get('summary', {}).get('sent', 0)
        for c in campaigns.values()
    )
    total_failed = sum(
        c.get('summary', {}).get('failed', 0)
        for c in campaigns.values()
    )
    
    return jsonify({
        'success': True,
        'stats': {
            'total_campaigns': len(campaigns),
            'total_recipients': total_recipients,
            'total_sent': total_sent,
            'total_failed': total_failed,
            'pending': total_recipients - total_sent - total_failed
        }
    })


@app.route('/api/excel-info')
def get_excel_info():
    """Check if openpyxl is available for Excel support."""
    try:
        import openpyxl
        return jsonify({
            'success': True,
            'excel_supported': True
        })
    except ImportError:
        return jsonify({
            'success': True,
            'excel_supported': False,
            'message': 'Install openpyxl for Excel support: pip install openpyxl'
        })


if __name__ == '__main__':
    # Ensure upload directory exists
    upload_dir = os.path.join(app.root_path, 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    
    # Run the app
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)
