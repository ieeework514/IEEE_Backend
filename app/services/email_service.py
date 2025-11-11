# app/services/email_service.py - Simplified for IEEE
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from jinja2 import Template
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EmailService:
    def __init__(self):
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_username = os.getenv("SMTP_USERNAME", "support@ieee-rgipt.org")
        self.smtp_password = os.getenv("SMTP_PASSWORD")
        self.from_email = os.getenv("FROM_EMAIL", "support@ieee-rgipt.org")
        self.from_name = os.getenv("FROM_NAME", "IEEE RGIPT")
        
        if not self.smtp_password:
            logger.warning("SMTP_PASSWORD not set. Email functionality will be limited.")

    def send_email(self, to_email: str, subject: str, html_content: str, text_content: Optional[str] = None) -> bool:
        """Send an email with HTML content"""
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.from_name} <{self.from_email}>"
            msg['To'] = to_email

            if text_content:
                part1 = MIMEText(text_content, 'plain')
                msg.attach(part1)

            part2 = MIMEText(html_content, 'html')
            msg.attach(part2)

            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.send_message(msg)

            logger.info(f"Email sent successfully to {to_email}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False

    def send_otp_email(self, to_email: str, otp_code: str, user_name: str, otp_type: str = "registration") -> bool:
        """Send OTP verification email"""
        if otp_type == "registration":
            subject = "Welcome to IEEE RGIPT - Verify Your Email"
            html_template = """
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Welcome to IEEE RGIPT</title>
                <style>
                    body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; background-color: #f8fafc; }
                    .container { max-width: 600px; margin: 0 auto; background-color: white; }
                    .header { background: linear-gradient(135deg, #00629B 0%, #003865 100%); padding: 40px 20px; text-align: center; }
                    .header h1 { color: white; margin: 0; font-size: 28px; font-weight: 600; }
                    .content { padding: 40px 20px; }
                    .otp-box { background: linear-gradient(135deg, #00629B 0%, #003865 100%); color: white; padding: 20px; border-radius: 12px; text-align: center; margin: 30px 0; }
                    .otp-code { font-size: 32px; font-weight: bold; letter-spacing: 8px; margin: 10px 0; }
                    .footer { background-color: #f1f5f9; padding: 20px; text-align: center; color: #64748b; }
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>🎓 Welcome to IEEE RGIPT!</h1>
                    </div>
                    <div class="content">
                        <h2>Hi {{ user_name }},</h2>
                        <p>Thank you for joining IEEE RGIPT Student Branch!</p>
                        <p>Please verify your email address using the OTP code below:</p>
                        <div class="otp-box">
                            <p style="margin: 0; font-size: 16px;">Your verification code is:</p>
                            <div class="otp-code">{{ otp_code }}</div>
                            <p style="margin: 0; font-size: 14px; opacity: 0.9;">This code will expire in 10 minutes</p>
                        </div>
                        <p>Best regards,<br>The IEEE RGIPT Team</p>
                    </div>
                    <div class="footer">
                        <p>© 2025 IEEE RGIPT. All rights reserved.</p>
                    </div>
                </div>
            </body>
            </html>
            """
        else:
            subject = "IEEE RGIPT - Email Verification"
            html_template = """
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Email Verification - IEEE RGIPT</title>
                <style>
                    body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; background-color: #f8fafc; }
                    .container { max-width: 600px; margin: 0 auto; background-color: white; }
                    .header { background: linear-gradient(135deg, #00629B 0%, #003865 100%); padding: 40px 20px; text-align: center; }
                    .header h1 { color: white; margin: 0; font-size: 28px; font-weight: 600; }
                    .content { padding: 40px 20px; }
                    .otp-box { background: linear-gradient(135deg, #00629B 0%, #003865 100%); color: white; padding: 20px; border-radius: 12px; text-align: center; margin: 30px 0; }
                    .otp-code { font-size: 32px; font-weight: bold; letter-spacing: 8px; margin: 10px 0; }
                    .footer { background-color: #f1f5f9; padding: 20px; text-align: center; color: #64748b; }
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>🔐 Email Verification</h1>
                    </div>
                    <div class="content">
                        <h2>Hi {{ user_name }},</h2>
                        <p>Please use the following verification code:</p>
                        <div class="otp-box">
                            <div class="otp-code">{{ otp_code }}</div>
                            <p style="margin: 0; font-size: 14px; opacity: 0.9;">This code will expire in 10 minutes</p>
                        </div>
                        <p>Best regards,<br>The IEEE RGIPT Team</p>
                    </div>
                    <div class="footer">
                        <p>© 2025 IEEE RGIPT. All rights reserved.</p>
                    </div>
                </div>
            </body>
            </html>
            """

        template = Template(html_template)
        html_content = template.render(user_name=user_name, otp_code=otp_code)
        
        text_content = f"""
        Hi {user_name},
        
        Your IEEE RGIPT verification code is: {otp_code}
        
        This code will expire in 10 minutes.
        
        Best regards,
        The IEEE RGIPT Team
        """

        return self.send_email(to_email, subject, html_content, text_content)

    def send_welcome_email(self, to_email: str, user_name: str) -> bool:
        """Send welcome email after successful verification"""
        subject = "🎉 Welcome to IEEE RGIPT!"
        
        html_template = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Welcome to IEEE RGIPT</title>
            <style>
                body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; background-color: #f8fafc; }
                .container { max-width: 600px; margin: 0 auto; background-color: white; }
                .header { background: linear-gradient(135deg, #00629B 0%, #003865 100%); padding: 40px 20px; text-align: center; }
                .header h1 { color: white; margin: 0; font-size: 28px; font-weight: 600; }
                .content { padding: 40px 20px; }
                .footer { background-color: #f1f5f9; padding: 20px; text-align: center; color: #64748b; }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🎉 Welcome to IEEE RGIPT!</h1>
                </div>
                <div class="content">
                    <h2>Congratulations, {{ user_name }}!</h2>
                    <p>Your email has been verified. Welcome to IEEE RGIPT Student Branch!</p>
                    <p>Best regards,<br>The IEEE RGIPT Team</p>
                </div>
                <div class="footer">
                    <p>© 2025 IEEE RGIPT. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        app_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
        template = Template(html_template)
        html_content = template.render(user_name=user_name, app_url=app_url)
        
        text_content = f"""
        Congratulations, {user_name}!
        
        Your IEEE RGIPT account is now active.
        
        Visit: {app_url}
        
        Best regards,
        The IEEE RGIPT Team
        """
        
        return self.send_email(to_email, subject, html_content, text_content)

