from flask import Flask, render_template, request, jsonify
import pandas as pd
import smtplib
import ssl
import os
import threading
import time
from datetime import datetime
import shutil
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders


app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
EMPLOYEE_FILE = "employees.xlsx"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
RECIPIENT_FOLDER = "uploads/recipients"
ATTACHMENT_FOLDER = "uploads/attachments"

os.makedirs(RECIPIENT_FOLDER, exist_ok=True)
os.makedirs(ATTACHMENT_FOLDER, exist_ok=True)
LOG_FOLDER = "logs"

os.makedirs(
    LOG_FOLDER,
    exist_ok=True
)
campaign_status = {
    "running": False,
    "total": 0,
    "sent": 0,
    "failed": 0,
    "logs": []
}


# -------------------------------
# Replace placeholders
# -------------------------------

def personalize_text(text, row):

    result = text

    for column in row.index:
        placeholder = f"{{{{{column}}}}}"

        value = str(row[column])

        result = result.replace(
            placeholder,
            value
        )

    return result


# -------------------------------
# Send single email
# -------------------------------

def send_email(
        server,
        sender_email,
        receiver_email,
        subject,
        body,
        attachment_paths
):

    

    message = MIMEMultipart()

    message["From"] = sender_email
    message["To"] = receiver_email
    message["Subject"] = subject

    message.attach(
        MIMEText(body, "html")
    )

    # Attach files
    for file_path in attachment_paths:

        with open(file_path, "rb") as attachment:

            part = MIMEBase(
                "application",
                "octet-stream"
            )

            part.set_payload(
                attachment.read()
            )

        encoders.encode_base64(part)

        part.add_header(
            "Content-Disposition",
            f'attachment; filename="{os.path.basename(file_path)}"'
        )

        message.attach(part)

    server.sendmail(
    sender_email,
    receiver_email,
    message.as_string()
)


# -------------------------------
# Bulk sender
# -------------------------------

def send_campaign(
        recipient_path,
        provider,
        sender_email,
        password,
        subject_template,
        body_template,
        attachment_paths
):
    print("send_campaign started")
    global campaign_status

    try:
        employees = pd.read_excel(
            recipient_path
        )
    except Exception as e:
        campaign_status["running"] = False
        campaign_status["logs"].append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "recipient": "System",
            "status": "failed",
            "error": f"Failed to load recipient file: {str(e)}"
        })
        return

    # ---------------------------
    # Detect Email Column
    # ---------------------------

    email_column = None

    for col in employees.columns:
        if str(col).strip().lower() == "email":
            email_column = col
            break

    if email_column is None:
        campaign_status["running"] = False
        campaign_status["logs"].append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "recipient": "System",
            "status": "failed",
            "error": "Email column not found"
        })
        return

    campaign_status["running"] = True
    campaign_status["total"] = len(employees)
    campaign_status["sent"] = 0
    campaign_status["failed"] = 0
    campaign_status["logs"] = []

    # ---------------------------
    # SMTP Setup (One Login)
    # ---------------------------

    if provider == "gmail":
        smtp_server = "smtp.gmail.com"
        port = 587
    else:
        smtp_server = "smtp.office365.com"
        port = 587

    context = ssl.create_default_context()

    try:

        server = smtplib.SMTP(
            smtp_server,
            port
        )

        server.starttls(
            context=context
        )

        server.login(
            sender_email,
            password
        )

        print("SMTP Login Successful")
        log_filename = (
        f"campaign_"
        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )
        log_path = os.path.join(
        LOG_FOLDER,
        log_filename
        )
        log_file = open(
        log_path,
        "w",
        encoding="utf-8"
        )
        log_file.write(
        f"Campaign Started\n"
        )
        log_file.write(
        f"Total Recipients: {len(employees)}\n\n"
        )
    except Exception as e:

        campaign_status["running"] = False

        campaign_status["logs"].append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "recipient": "System",
            "status": "failed",
            "error": f"SMTP Login Failed: {str(e)}"
        })

        return

    campaign_status["logs"].append({
        "time": datetime.now().strftime("%H:%M:%S"),
        "recipient": "System",
        "status": "info",
        "error": f"Starting campaign. Total recipients: {len(employees)}"
    })

    # ---------------------------
    # Send Emails
    # ---------------------------

    for _, row in employees.iterrows():

        recipient = "Unknown"

        try:

            recipient = str(
                row.get(email_column, "")
            ).strip()

            if not recipient or "@" not in recipient:
                raise Exception(
                    "Missing or invalid email address"
                )

            print(
                f"Sending to {recipient}"
            )

            subject = personalize_text(
                subject_template or "",
                row
            )

            body = personalize_text(
                body_template or "",
                row
            )

            send_email(
                server,
                sender_email,
                recipient,
                subject,
                body,
                attachment_paths
            )

            campaign_status["sent"] += 1
            log_file.write(
            f"[{datetime.now().strftime('%H:%M:%S')}] "
            f"SENT -> {recipient}\n"
            )
            campaign_status["logs"].append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "recipient": recipient,
                "status": "sent",
                "error": ""
            })

        except Exception as e:

            campaign_status["failed"] += 1
            log_file.write(
            f"[{datetime.now().strftime('%H:%M:%S')}] "
            f"FAILED -> {recipient}\n"
            )

            log_file.write(
            f"ERROR: {str(e)}\n\n"
            )
            campaign_status["logs"].append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "recipient": recipient,
                "status": "failed",
                "error": str(e)
            })

            print(
                f"Error sending to {recipient}: {e}"
            )

    # ---------------------------
    # Logout
    # ---------------------------

    try:
        server.quit()
    except:
        pass

    campaign_status["running"] = False
    log_file.write("\n")

    log_file.write(
    f"Campaign Finished\n"
    )

    log_file.write(
    f"Sent: {campaign_status['sent']}\n"
    )

    log_file.write(
    f"Failed: {campaign_status['failed']}\n"
    )

    log_file.close()
    # ---------------------------
# Delete Temporary Files
# ---------------------------

    try:

        if os.path.exists(recipient_path):
            os.remove(recipient_path)

        for file_path in attachment_paths:

            if os.path.exists(file_path):
                os.remove(file_path)

        print("Temporary files deleted")

    except Exception as e:

        print(
        f"Cleanup Error: {e}"
    )
    campaign_status["logs"].append({
        "time": datetime.now().strftime("%H:%M:%S"),
        "recipient": "System",
        "status": "info",
        "error": f"Campaign finished. Sent: {campaign_status['sent']}, Failed: {campaign_status['failed']}"
    })


@app.route(
    "/validate-recipients",
    methods=["POST"]
)
def validate_recipients():

    file = request.files.get(
        "recipient_file"
    )

    if not file:

        return jsonify({
            "success": False,
            "error": "No file uploaded"
        })

    try:

        df = pd.read_excel(file)

        email_found = False

        for col in df.columns:
            if col.strip().lower() == "email":
                email_found = True
                break

        if not email_found:
            return jsonify({
        "success": False,
        "error": "Email column missing"
    })
        

        return jsonify({

            "success": True,

            "recipient_count":
                len(df),

            "columns":
                list(df.columns)

        })

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        })

# -------------------------------
# Dashboard
# -------------------------------

@app.route("/")
def index():

    try:

        employees = pd.read_excel(
            EMPLOYEE_FILE
        )

        recipient_count = len(
            employees
        )

    except:

        recipient_count = 0

    return render_template(
        "index.html",
        recipient_count=recipient_count
    )


# -------------------------------
# Send Campaign
# -------------------------------

@app.route(
    "/send",
    methods=["POST"]
)
def send():
    global campaign_status
    print("Send button route hit")
    if campaign_status["running"]:
        return jsonify({
            "status": "error",
            "message": "A campaign is already running"
        })

    provider = request.form.get("provider")
    sender_email = request.form.get("email")
    password = request.form.get("password")
    subject = request.form.get("subject")
    body = request.form.get("body")

    recipient_file = request.files.get("recipient_file")
    if not recipient_file or recipient_file.filename == "":
        return jsonify({
            "status": "error",
            "message": "Please upload a recipient Excel file first"
        })

    # Save recipient file
    recipient_filename = f"recipients_{int(time.time())}.xlsx"
    recipient_path = os.path.join(RECIPIENT_FOLDER, recipient_filename)
    recipient_file.save(recipient_path)

    # Save attachments
    files = request.files.getlist("attachments")
    attachment_paths = []
    for file in files:
        if file.filename == "":
            continue
        path = os.path.join(ATTACHMENT_FOLDER, file.filename)
        file.save(path)
        attachment_paths.append(path)

    # Reset campaign status and initialize
    campaign_status = {
        "running": True,
        "total": 0,
        "sent": 0,
        "failed": 0,
        "logs": [{
            "time": datetime.now().strftime("%H:%M:%S"),
            "recipient": "System",
            "status": "info",
            "error": "Initializing campaign..."
        }]
    }

    # Start thread with the correct 7 arguments!
    thread = threading.Thread(
        target=send_campaign,
        args=(
            recipient_path,
            provider,
            sender_email,
            password,
            subject,
            body,
            attachment_paths
        )
    )
    thread.start()

    return jsonify({
        "status": "success",
        "message": "Campaign started successfully!"
    })


# -------------------------------
# Status Polling
# -------------------------------

@app.route("/status", methods=["GET"])
def status():
    global campaign_status
    return jsonify(campaign_status)


# -------------------------------
# Preview
# -------------------------------

@app.route(
    "/preview",
    methods=["POST"]
)
def preview():

    subject_template = request.form.get(
        "subject"
    )

    body_template = request.form.get(
        "body"
    )

    file = request.files.get("recipient_file")
    if not file:
        return jsonify({
            "success": False,
            "error": "Please upload a recipient Excel file first"
        })

    try:
        employees = pd.read_excel(file)
        if len(employees) == 0:
            return jsonify({
                "success": False,
                "error": "The uploaded Excel file is empty"
            })

        first_row = employees.iloc[0]
        email_column = None

        for col in employees.columns:
            if str(col).strip().lower() == "email":
                email_column = col
                break
        preview_subject = personalize_text(
            subject_template or "",
            first_row
        )

        preview_body = personalize_text(
            body_template or "",
            first_row
        )

        return jsonify({
            "success": True,
            "recipient": str(first_row.get(email_column, "N/A")),
            "subject": preview_subject,
            "body": preview_body,
            "total_recipients": len(employees)
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to parse Excel file: {str(e)}"
        })


# -------------------------------
# Email List for Clickable Stats
# -------------------------------

@app.route("/email-list/<list_type>", methods=["GET"])
def email_list(list_type):
    global campaign_status
    logs = campaign_status.get("logs", [])
    if list_type == "sent":
        emails = [{"email": l["recipient"], "error": ""} for l in logs if l["status"] == "sent"]
    elif list_type == "failed":
        emails = [{"email": l["recipient"], "error": l.get("error", "")} for l in logs if l["status"] == "failed"]
    else:
        emails = [{"email": l["recipient"], "error": l.get("error", "")} for l in logs if l["status"] in ("sent", "failed")]
    return jsonify({"success": True, "emails": emails})


# -------------------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)