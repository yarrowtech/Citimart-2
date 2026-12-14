'''
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv
import os

load_dotenv()

EMAIL_HOST = os.getenv('EMAIL_HOST')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))  # safe fallback
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')

# ✅ Debug prints to verify .env is working
print("SMTP HOST:", EMAIL_HOST)
print("SMTP USER:", EMAIL_HOST_USER)
print("SMTP PASS Length:", len(EMAIL_HOST_PASSWORD) if EMAIL_HOST_PASSWORD else "None")

def send_email(to_email, subject, body):
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = EMAIL_HOST_USER
    msg['To'] = to_email

    try:
        server = smtplib.SMTP(EMAIL_HOST, EMAIL_PORT)
        server.starttls()
        server.login(EMAIL_HOST_USER, EMAIL_HOST_PASSWORD)
        server.sendmail(EMAIL_HOST_USER, [to_email], msg.as_string())
        server.quit()
        print("Email sent successfully.")
        return True
    except Exception as e:
        print("Email send error:", e)
        return False

#----Vendor approval email ------
def send_vendor_approval_email(vendor_email, vendor_name, reset_token):
    try:
        link = f"{os.getenv('FRONTEND_URL')}/set-password/{reset_token}"
        subject = "Your Vendor Account has been Approved!"
        body = f"""
Hi {vendor_name},

Congratulations! Your vendor application has been approved by Citimart Admin.

To activate your account, please click the link below to set your password:

{link}

This link is valid for one-time use only.

If you did not request this, please ignore this email.

Thank you,
Citimart Team
"""
        return send_email(vendor_email, subject, body)
    except Exception as e:
        print("Vendor approval email error:", e)
        return False
'''

import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv
import os
from datetime import datetime

load_dotenv()

# Fallback used only until an admin saves SMTP settings through the Admin
# Settings UI — see _get_smtp_config() below. Kept so existing deployments
# that only have .env configured keep working unchanged.
ENV_EMAIL_HOST = os.getenv('EMAIL_HOST')
ENV_EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
ENV_EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
ENV_EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
FRONTEND_URL = os.getenv('FRONTEND_URL')

_SMTP_CACHE = {"config": None, "fetched_at": 0.0}
_SMTP_CACHE_TTL_SECONDS = 60


def invalidate_smtp_cache():
    """Call right after an admin saves new SMTP settings so the next
    send_email() picks them up immediately instead of waiting out the TTL."""
    _SMTP_CACHE["config"] = None
    _SMTP_CACHE["fetched_at"] = 0.0


def _get_smtp_config():
    """Admin-configured SMTP settings (Mongo, password encrypted at rest)
    take priority; .env is the fallback for deployments that haven't set
    anything in the Admin Settings UI yet. Result is cached briefly so a
    burst of emails doesn't hit the DB every time."""
    now = time.time()
    cached = _SMTP_CACHE["config"]
    if cached is not None and now - _SMTP_CACHE["fetched_at"] < _SMTP_CACHE_TTL_SECONDS:
        return cached

    config = {
        "host": ENV_EMAIL_HOST,
        "port": ENV_EMAIL_PORT,
        "user": ENV_EMAIL_HOST_USER,
        "password": ENV_EMAIL_HOST_PASSWORD,
        "from_address": ENV_EMAIL_HOST_USER,
        "use_tls": True,
    }
    try:
        from database import platform_settings_collection
        from utils.crypto_utils import decrypt_secret
        doc = platform_settings_collection.find_one({"_id": "platform"}) or {}
        smtp = doc.get("smtp") or {}
        if smtp.get("host") and smtp.get("user"):
            config = {
                "host": smtp["host"],
                "port": int(smtp.get("port") or 587),
                "user": smtp["user"],
                "password": decrypt_secret(smtp.get("password", "")) or ENV_EMAIL_HOST_PASSWORD,
                "from_address": smtp.get("fromAddress") or smtp["user"],
                "use_tls": bool(smtp.get("useTls", True)),
            }
    except Exception as e:
        print("SMTP config lookup failed, falling back to .env:", e)

    _SMTP_CACHE["config"] = config
    _SMTP_CACHE["fetched_at"] = now
    return config


# ----------------------------
# Generic send_email
# ----------------------------
def send_email(to_email, subject, body, html=False):
    config = _get_smtp_config()
    try:
        msg = MIMEMultipart("alternative")
        msg['Subject'] = subject
        msg['From'] = config["from_address"] or config["user"]
        msg['To'] = to_email

        if html:
            part = MIMEText(body, "html")
        else:
            part = MIMEText(body, "plain")

        msg.attach(part)

        server = smtplib.SMTP(config["host"], config["port"])
        if config["use_tls"]:
            server.starttls()
        server.login(config["user"], config["password"])
        server.sendmail(config["user"], [to_email], msg.as_string())
        server.quit()
        print("Email sent successfully.")
        return True
    except Exception as e:
        print("Email send error:", e)
        return False

# ----------------------------
# Vendor Approval Email (plain text)
# ----------------------------
def send_vendor_approval_email(vendor_email, vendor_name, reset_token):
    try:
        link = f"{FRONTEND_URL}/set-password/{reset_token}"
        subject = "Your Vendor Account has been Approved!"
        body = f"""Hi {vendor_name},

Congratulations! Your vendor application has been approved by Citimart Admin.

To activate your account, please click the link below to set your password:

{link}

This link is valid for one-time use only.

If you did not request this, please ignore this email.

Thank you,
Citimart Team
"""
        return send_email(vendor_email, subject, body)  # plain text
    except Exception as e:
        print("Vendor approval email error:", e)
        return False

# ----------------------------
# Subuser Invitation Email (HTML)
# ----------------------------
from urllib.parse import quote
def send_subuser_invitation_email(subuser_email, parent_type, role, permissions, setup_token):
    try:
        

        setup_link = f"{FRONTEND_URL}/subuser/setup?token={quote(setup_token)}"

        subject = "Complete Your Subuser Setup"

        # HTML permissions list
        permissions_list = "".join(
            f"<li>{perm.capitalize()}</li>" for perm, allowed in permissions.items() if allowed
        )

        html_body = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Welcome to Citimart</title>
  <style>
    body {{ margin:0; padding:0; font-family: Arial, sans-serif; background-color:#f4f4f4; }}
    .container {{ max-width:600px; margin:auto; background:#ffffff; border-radius:8px; overflow:hidden; }}
    .header {{ background-color:#007bff; padding:20px; text-align:center; color:#ffffff; }}
    .header h1 {{ margin:0; font-size:28px; }}
    .content {{ padding:20px; color:#333333; font-size:16px; line-height:1.5; }}
    .btn {{ background-color:#28a745; color:#ffffff; padding:12px 24px; text-decoration:none; border-radius:4px; font-weight:bold; display:inline-block; }}
    .footer {{ background:#f4f4f4; text-align:center; padding:10px; font-size:12px; color:#888888; }}
    hr {{ border:none; border-top:1px solid #eeeeee; margin:20px 0; }}
    ul {{ padding-left:20px; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>Welcome to Citimart</h1>
    </div>
    <div class="content">
      <p>Hello,</p>
      <p>You’ve been invited as a <strong>Subuser</strong> under <strong>{parent_type}</strong>.</p>
      <p><strong>Role:</strong> {role}</p>
      <p><strong>Permissions:</strong></p>
      <ul>{permissions_list}</ul>
      <p style="text-align:center; margin:30px 0;">
        <a href="{setup_link}" class="btn">Setup My Account</a>
      </p>
      <p>Please complete your account setup within <strong>24 hours</strong>.</p>
      <hr>
      <p style="font-size:12px; color:#888888;">If you did not expect this invitation, please ignore this email.</p>
    </div>
    <div class="footer">
      &copy; {datetime.utcnow().year} Citimart. All rights reserved.
    </div>
  </div>
</body>
</html>
"""
        return send_email(subuser_email, subject, html_body, html=True)
    except Exception as e:
        print("Subuser invitation email error:", e)
        return False

# ----------------------------
# Guest → Registration Invite Email (HTML)
# ----------------------------
def send_guest_invite_email(guest_email, register_link, product_name=None):
    try:
        subject = "Join Citimart — finish what you started!"

        interest_line = (
            f"<p>We noticed you were checking out <strong>{product_name}</strong> — "
            f"create your free account to add it to your cart or wishlist.</p>"
            if product_name else
            "<p>Create your free account to shop, save items to your wishlist, and checkout faster.</p>"
        )

        html_body = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Join Citimart</title>
  <style>
    body {{ margin:0; padding:0; font-family: Arial, sans-serif; background-color:#f4f4f4; }}
    .container {{ max-width:600px; margin:auto; background:#ffffff; border-radius:8px; overflow:hidden; }}
    .header {{ background: linear-gradient(135deg,#ff3f6c,#ff8c42); padding:24px; text-align:center; color:#ffffff; }}
    .header h1 {{ margin:0; font-size:26px; }}
    .content {{ padding:24px; color:#333333; font-size:15px; line-height:1.6; }}
    .btn {{ background-color:#ff3f6c; color:#ffffff; padding:12px 28px; text-decoration:none; border-radius:6px; font-weight:bold; display:inline-block; }}
    .footer {{ background:#f4f4f4; text-align:center; padding:12px; font-size:12px; color:#888888; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>Welcome to Citimart 👋</h1>
    </div>
    <div class="content">
      <p>Hi there,</p>
      {interest_line}
      <p style="text-align:center; margin:28px 0;">
        <a href="{register_link}" class="btn">Create My Account</a>
      </p>
      <p style="font-size:12px; color:#888888;">If you didn't request this, you can safely ignore this email.</p>
    </div>
    <div class="footer">
      &copy; {datetime.utcnow().year} Citimart. All rights reserved.
    </div>
  </div>
</body>
</html>
"""
        return send_email(guest_email, subject, html_body, html=True)
    except Exception as e:
        print("Guest invite email error:", e)
        return False


# ----------------------------
# Order status update email (customer CRM: order lifecycle)
# ----------------------------
ORDER_STATUS_MESSAGES = {
    "placed": "We've received your order and it's being prepared.",
    "paid": "Your payment was received — your order is being prepared.",
    "shipped": "Your order is on its way!",
    "delivered": "Your order has been delivered. We hope you love it!",
    "cancelled": "Your order has been cancelled.",
}


def send_order_status_email(customer_email, customer_name, order_id, status, item_count, final_amount):
    try:
        status_key = (status or "").strip().lower()
        message = ORDER_STATUS_MESSAGES.get(status_key, f"Your order status is now: {status}.")

        subject = f"Citimart Order Update — {status.title() if status else 'Updated'}"
        html_body = f"""
<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;">
  <h2 style="color:#0a8894;">Order Update</h2>
  <p>Hi {customer_name or 'there'},</p>
  <p>{message}</p>
  <table style="width:100%;border-collapse:collapse;margin:16px 0;">
    <tr><td style="padding:6px 0;color:#555;">Order ID</td><td style="padding:6px 0;"><b>{order_id}</b></td></tr>
    <tr><td style="padding:6px 0;color:#555;">Items</td><td style="padding:6px 0;">{item_count}</td></tr>
    <tr><td style="padding:6px 0;color:#555;">Amount</td><td style="padding:6px 0;">&#8377;{final_amount}</td></tr>
    <tr><td style="padding:6px 0;color:#555;">Status</td><td style="padding:6px 0;"><b>{status}</b></td></tr>
  </table>
  <p>Thanks for shopping with Citimart!</p>
</div>
"""
        return send_email(customer_email, subject, html_body, html=True)
    except Exception as e:
        print("Order status email error:", e)
        return False
