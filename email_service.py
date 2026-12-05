"""
Email Service Module
Handles SMTP configuration and email sending functionality.
"""

import base64
import json
import os
import smtplib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
from typing import Dict, List, Optional


class EmailService:
    """Service for sending emails via SMTP with personalization."""
    
    def __init__(self, smtp_host=None, smtp_port=None, smtp_user=None, smtp_pass=None, from_name=None):
        """Initialize email service with SMTP configuration."""
        self.smtp_host = smtp_host or os.environ.get('SMTP_HOST', 'smtp.gmail.com')
        self.smtp_port = int(smtp_port or os.environ.get('SMTP_PORT', '587'))
        self.smtp_user = smtp_user or os.environ.get('SMTP_USERNAME', '')
        self.smtp_pass = smtp_pass or os.environ.get('SMTP_PASSWORD', '')
        self.from_name = from_name or os.environ.get('SMTP_FROM_NAME', 'Email Campaign')
        self.from_email = self.smtp_user
        self.gmail_client_id = os.environ.get('GMAIL_CLIENT_ID', '').strip()
        self.gmail_client_secret = os.environ.get('GMAIL_CLIENT_SECRET', '').strip()
        self.gmail_refresh_token = os.environ.get('GMAIL_REFRESH_TOKEN', '').strip()
        self._gmail_access_token = None
        self._gmail_token_expiry = 0
        self.sent_history = []
        self.failed_history = []

    def _use_gmail_api(self) -> bool:
        """Return True when Gmail OAuth2 HTTPS credentials are configured."""
        return bool(self.gmail_client_id and self.gmail_client_secret and self.gmail_refresh_token)

    def _get_gmail_access_token(self) -> str:
        """Fetch or reuse a Gmail OAuth2 access token using the refresh token."""
        if self._gmail_access_token and time.time() < self._gmail_token_expiry - 30:
            return self._gmail_access_token

        payload = urllib.parse.urlencode({
            'client_id': self.gmail_client_id,
            'client_secret': self.gmail_client_secret,
            'refresh_token': self.gmail_refresh_token,
            'grant_type': 'refresh_token'
        }).encode('utf-8')

        req = urllib.request.Request(
            'https://oauth2.googleapis.com/token',
            data=payload,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8'))

        token = data.get('access_token')
        if not token:
            raise ValueError('Failed to obtain Gmail access_token')

        self._gmail_access_token = token
        self._gmail_token_expiry = time.time() + int(data.get('expires_in', 3600))
        return token

    def _send_via_gmail_api(self, msg) -> None:
        """Send an email message via Gmail REST API over HTTPS (port 443)."""
        access_token = self._get_gmail_access_token()
        raw_message = base64.urlsafe_b64encode(msg.as_bytes()).decode('ascii')
        body = json.dumps({'raw': raw_message}).encode('utf-8')

        req = urllib.request.Request(
            'https://gmail.googleapis.com/gmail/v1/users/me/messages/send',
            data=body,
            headers={
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            },
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status not in (200, 201, 202):
                raise RuntimeError(f'Gmail API returned HTTP {resp.status}')
    
    def template_variables(self, template: str, recipient: Dict) -> str:
        """Replace template placeholders with recipient data."""
        result = template
        name = str(recipient.get('name', ''))
        email = str(recipient.get('email', ''))
        now = datetime.now()

        result = re.sub(r'\{\{\s*name\s*\}\}', lambda _: name, result, flags=re.IGNORECASE)
        result = re.sub(r'\{\{\s*email\s*\}\}', lambda _: email, result, flags=re.IGNORECASE)
        result = re.sub(r'\{\{\s*timestamp\s*\}\}', now.strftime('%Y-%m-%d %H:%M:%S'), result, flags=re.IGNORECASE)
        result = re.sub(r'\{\{\s*date\s*\}\}', now.strftime('%Y-%m-%d'), result, flags=re.IGNORECASE)

        return result
    
    def send_single_email(self, recipient: Dict, subject: str, body: str, is_html: bool = False) -> Dict:
        """
        Send a single personalized email to a recipient.
        
        Returns:
            Dict with 'success' (bool), 'message' (str), 'timestamp' (str)
        """
        result = {
            'success': False,
            'message': '',
            'timestamp': datetime.now().isoformat(),
            'recipient': recipient
        }
        
        try:
            # Personalize subject and body
            personalized_subject = self.template_variables(subject, recipient)
            personalized_body = self.template_variables(body, recipient)
            
            # Create message
            if is_html:
                msg = MIMEMultipart('alternative')
                msg['Subject'] = personalized_subject
                msg['From'] = f"{self.from_name} <{self.from_email}>"
                msg['To'] = recipient['email']
                
                text_part = MIMEText(personalized_body, 'plain')
                html_part = MIMEText(personalized_body, 'html')
                msg.attach(text_part)
                msg.attach(html_part)
            else:
                msg = MIMEMultipart()
                msg['Subject'] = personalized_subject
                msg['From'] = f"{self.from_name} <{self.from_email}>"
                msg['To'] = recipient['email']
                msg.attach(MIMEText(personalized_body, 'plain'))
            
            if self._use_gmail_api():
                self._send_via_gmail_api(msg)
            else:
                if not self.smtp_user or not self.smtp_pass:
                    raise ValueError('SMTP credentials not configured (SMTP_USERNAME / SMTP_PASSWORD missing)')

                # Send via SMTP (short timeout avoids Render/Gunicorn HTTP proxy timeouts)
                if self.smtp_port == 465:
                    with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=8) as server:
                        server.login(self.smtp_user, self.smtp_pass)
                        server.send_message(msg)
                else:
                    with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=8) as server:
                        server.ehlo()
                        server.starttls()
                        server.ehlo()
                        server.login(self.smtp_user, self.smtp_pass)
                        server.send_message(msg)
            
            result['success'] = True
            result['message'] = 'Email sent successfully'
            self.sent_history.append({
                'recipient': recipient,
                'subject': personalized_subject,
                'message': result['message'],
                'timestamp': result['timestamp']
            })
            
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8', errors='replace')
            result['message'] = f'Gmail API error ({e.code}): {err_body}'
            self.failed_history.append({
                'recipient': recipient,
                'error': result['message'],
                'timestamp': result['timestamp']
            })
        except smtplib.SMTPAuthenticationError as e:
            result['message'] = f'Authentication failed: {str(e)}'
            self.failed_history.append({
                'recipient': recipient,
                'error': result['message'],
                'timestamp': result['timestamp']
            })
        except smtplib.SMTPRecipientsRefused as e:
            result['message'] = f'Recipient refused: {str(e)}'
            self.failed_history.append({
                'recipient': recipient,
                'error': result['message'],
                'timestamp': result['timestamp']
            })
        except smtplib.SMTPDataError as e:
            result['message'] = f'Data rejected: {str(e)}'
            self.failed_history.append({
                'recipient': recipient,
                'error': result['message'],
                'timestamp': result['timestamp']
            })
        except smtplib.SMTPException as e:
            result['message'] = f'SMTP error: {str(e)}'
            self.failed_history.append({
                'recipient': recipient,
                'error': result['message'],
                'timestamp': result['timestamp']
            })
        except Exception as e:
            result['message'] = f'Unexpected error: {str(e)}'
            self.failed_history.append({
                'recipient': recipient,
                'error': result['message'],
                'timestamp': result['timestamp']
            })
        
        return result
    
    def send_campaign(self, recipients: List[Dict], subject: str, body: str, is_html: bool = False, 
                      progress_callback: Optional[callable] = None) -> Dict:
        """
        Send an email campaign to multiple recipients.
        
        Args:
            recipients: List of recipient dicts with 'name' and 'email'
            subject: Email subject template
            body: Email body template
            is_html: Whether body is HTML
            progress_callback: Optional callback for progress updates
        
        Returns:
            Dict with 'results' (list), 'summary' (dict)
        """
        results = []
        summary = {
            'total': len(recipients),
            'sent': 0,
            'failed': 0,
            'pending': 0
        }
        
        for i, recipient in enumerate(recipients):
            # Call progress callback before sending
            if progress_callback:
                progress_callback(i, recipient, 'sending')
            
            result = self.send_single_email(recipient, subject, body, is_html)
            results.append(result)
            
            if result['success']:
                summary['sent'] += 1
                if progress_callback:
                    progress_callback(i + 1, recipient, 'sent', result)
            else:
                summary['failed'] += 1
                if progress_callback:
                    progress_callback(i + 1, recipient, 'failed', result)
        
        return {
            'results': results,
            'summary': summary,
            'timestamp': datetime.now().isoformat()
        }
    
    def get_history(self, limit: int = 100) -> List[Dict]:
        """Get email sending history."""
        combined = self.sent_history + self.failed_history
        combined.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        return combined[:limit]
    
    def get_stats(self) -> Dict:
        """Get email statistics and delivery records."""
        return {
            'total_sent': len(self.sent_history),
            'total_failed': len(self.failed_history),
            'recent_sent': list(self.sent_history),
            'recent_failed': list(self.failed_history)
        }


if __name__ == "__main__":
    # Test the service (requires valid credentials)
    print("EmailService module loaded successfully")
    print("Configure SMTP settings via environment variables or constructor")
