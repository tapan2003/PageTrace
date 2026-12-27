"""Generate the three fictional manuals and the labeled evaluation set."""
from io import BytesIO
from textwrap import wrap

from reportlab.pdfgen.canvas import Canvas

PAGES = [
    ("Atlas", "Backups", "Atlas creates a full backup at 02:00 UTC every Sunday. Incremental backups run on weekdays. Use the history view to see the last successful run."),
    ("Atlas", "Retention", "Atlas retains daily snapshots for 14 days. Older copies are automatically removed to free disk space. Monthly archives have a separate policy."),
    ("Atlas", "Restore", "To recover an Atlas database, select Restore in the console and enter the snapshot identifier. The recovery operation creates a separate database."),
    ("Atlas", "Access", "Only the Atlas owner can transfer ownership of a workspace. Editors can invite new members but cannot change the owner."),
    ("Atlas", "Import", "Atlas accepts CSV files for bulk imports. The first row must contain column names. Empty rows are ignored."),
    ("Atlas", "Storage", "The Atlas storage quota is 20 GB per workspace. Archived files count towards the quota. The usage panel shows the remaining capacity."),
    ("Atlas", "Export", "Atlas exports audit records as JSON. The export includes the actor, operation and timestamp. The download link expires after one hour."),
    ("Atlas", "Authentication", "Atlas supports single sign-on through SAML. The identity provider must send a verified email address. Local credentials remain available for administrators."),
    ("Atlas", "Notifications", "Atlas sends backup failure alerts to the workspace administrator by email. Successful jobs appear only in the history view."),
    ("Atlas", "Maintenance", "The Atlas maintenance window starts at 03:30 UTC on Saturday. Read operations remain available while writes are paused."),
    ("Beacon", "Requests", "Beacon allows 120 requests per minute for each API key. Excess traffic receives a status code of 429. Clients should respect the retry header."),
    ("Beacon", "Credentials", "Rotate a Beacon API key from the Security tab. The previous key remains valid for 15 minutes. Store the replacement in a secret manager."),
    ("Beacon", "Tokens", "A Beacon access token expires after 60 minutes. Applications should refresh it before starting a long upload. Expired tokens cannot be reused."),
    ("Beacon", "Network", "Beacon uses port 8443 for secure connections. Firewalls must allow outgoing traffic to the service. Plain HTTP is disabled."),
    ("Beacon", "Retries", "Beacon retries failed webhook deliveries up to five times. The delay doubles after every attempt. The delivery log records the response code."),
    ("Beacon", "Payload", "The maximum Beacon webhook payload is 2 MB. Larger messages must be split into smaller batches. Compressing a message does not change the limit."),
    ("Beacon", "Verification", "Beacon signs each webhook with HMAC-SHA256. The receiver should verify the signature before processing the event. The signing key is separate from the API key."),
    ("Beacon", "Logs", "Beacon keeps request logs for 30 days. The logs contain status codes and request identifiers. Sensitive headers are redacted."),
    ("Beacon", "Pagination", "The Beacon list endpoint returns 50 records by default. Pass the cursor from the previous response to get the next page."),
    ("Beacon", "Status", "The Beacon health endpoint is /healthz. A successful health check returns HTTP 200. The endpoint does not expose customer data."),
    ("Cedar", "Workers", "Cedar starts with three workers per queue. Each worker processes one job at a time. The dashboard reports the number of active workers."),
    ("Cedar", "Timeout", "A Cedar job times out after 90 seconds. Long jobs should save their progress before reaching the deadline. The worker then releases the slot."),
    ("Cedar", "Scheduling", "Cedar schedules recurring jobs in UTC. The scheduler ignores the time zone of the browser. The next execution time appears on the schedule page."),
    ("Cedar", "Failure", "Cedar moves failed jobs to the dead-letter queue after three attempts. An operator can replay the jobs after fixing the underlying problem."),
    ("Cedar", "Priority", "Cedar assigns new jobs normal priority by default. High priority jobs run first. Jobs with the same priority run in submission order."),
    ("Cedar", "Encryption", "Cedar encrypts stored job data with AES-256. The encryption keys are managed by the service. Traffic between workers is encrypted separately."),
    ("Cedar", "Pause", "Use the Pause button to stop Cedar from taking new jobs. Running jobs finish normally. Resume the queue to start accepting work again."),
    ("Cedar", "Metrics", "Cedar publishes queue depth metrics every 15 seconds. A dashboard displays the number of waiting jobs. The chart uses a rolling average."),
    ("Cedar", "Scaling", "Cedar can scale to a maximum of 12 workers per queue. Automatic scaling depends on the backlog. Idle workers are removed gradually."),
    ("Cedar", "Cleanup", "Cedar deletes completed jobs after seven days. Failed jobs remain available for investigation. The cleanup task runs once per night."),
]

QUESTIONS = [
    ("When does Atlas run its full backup?", [("Atlas.pdf", 1, "02:00 UTC")]),
    ("How long does Atlas keep daily snapshots?", [("Atlas.pdf", 2, "14 days")]),
    ("Which identifier do I need to recover an Atlas database?", [("Atlas.pdf", 3, "snapshot identifier")]),
    ("Who can hand over control of an Atlas workspace?", [("Atlas.pdf", 4, "owner")]),
    ("Which file format does Atlas accept for batch uploads?", [("Atlas.pdf", 5, "CSV")]),
    ("What is the maximum storage per Atlas workspace?", [("Atlas.pdf", 6, "20 GB")]),
    ("What format are Atlas audit records exported in?", [("Atlas.pdf", 7, "JSON")]),
    ("What protocol does Atlas use for single sign-on?", [("Atlas.pdf", 8, "SAML")]),
    ("How does Atlas notify an administrator of a failed backup?", [("Atlas.pdf", 9, "email")]),
    ("When does Saturday maintenance start for Atlas?", [("Atlas.pdf", 10, "03:30 UTC")]),
    ("What is the Beacon rate limit per minute?", [("Beacon.pdf", 1, "120")]),
    ("Where do I rotate a Beacon API key?", [("Beacon.pdf", 2, "Security")]),
    ("How long is a Beacon access token valid?", [("Beacon.pdf", 3, "60 minutes")]),
    ("Which port must I open for secure Beacon traffic?", [("Beacon.pdf", 4, "8443")]),
    ("How many times will Beacon try a failed webhook again?", [("Beacon.pdf", 5, "five")]),
    ("What is the largest webhook payload Beacon supports?", [("Beacon.pdf", 6, "2 MB")]),
    ("Which algorithm signs Beacon webhooks?", [("Beacon.pdf", 7, "HMAC-SHA256")]),
    ("How long does Beacon retain request logs?", [("Beacon.pdf", 8, "30 days")]),
    ("What is the default page size for a Beacon list request?", [("Beacon.pdf", 9, "50")]),
    ("Which path checks the health of Beacon?", [("Beacon.pdf", 10, "/healthz")]),
    ("How many workers does Cedar start per queue?", [("Cedar.pdf", 1, "three")]),
    ("What is the time limit for a Cedar job?", [("Cedar.pdf", 2, "90 seconds")]),
    ("What time zone does Cedar use for recurring jobs?", [("Cedar.pdf", 3, "UTC")]),
    ("Where do Cedar jobs go after repeated failures?", [("Cedar.pdf", 4, "dead-letter queue")]),
    ("Which priority does Cedar assign to new jobs?", [("Cedar.pdf", 5, "normal")]),
    ("How does Cedar encrypt job data at rest?", [("Cedar.pdf", 6, "AES-256")]),
    ("What button stops Cedar from picking up new jobs?", [("Cedar.pdf", 7, "Pause")]),
    ("How often does Cedar publish queue depth metrics?", [("Cedar.pdf", 8, "15 seconds")]),
    ("What is the upper limit on Cedar workers per queue?", [("Cedar.pdf", 9, "12")]),
    ("When does Cedar remove completed jobs?", [("Cedar.pdf", 10, "seven days")]),
    ("When does Atlas run its full backup? How long does Atlas keep daily snapshots?", [("Atlas.pdf", 1, "02:00 UTC"), ("Atlas.pdf", 2, "14 days")]),
    ("What is the maximum storage per Atlas workspace? How many times will Beacon try a failed webhook again?", [("Atlas.pdf", 6, "20 GB"), ("Beacon.pdf", 5, "five")]),
    ("Which algorithm signs Beacon webhooks? How does Cedar encrypt job data at rest?", [("Beacon.pdf", 7, "HMAC-SHA256"), ("Cedar.pdf", 6, "AES-256")]),
    ("What is the upper limit on Cedar workers per queue? When does Cedar remove completed jobs?", [("Cedar.pdf", 9, "12"), ("Cedar.pdf", 10, "seven days")]),
    ("Who can hand over control of an Atlas workspace? What protocol does Atlas use for single sign-on?", [("Atlas.pdf", 4, "owner"), ("Atlas.pdf", 8, "SAML")]),
    ("Which identifier do I need to recover an Atlas database? When does Saturday maintenance start for Atlas?", [("Atlas.pdf", 3, "snapshot identifier"), ("Atlas.pdf", 10, "03:30 UTC")]),
    ("How long is a Beacon access token valid? How long does Beacon retain request logs?", [("Beacon.pdf", 3, "60 minutes"), ("Beacon.pdf", 8, "30 days")]),
    ("Which port must I open for secure Beacon traffic? Which path checks the health of Beacon?", [("Beacon.pdf", 4, "8443"), ("Beacon.pdf", 10, "/healthz")]),
    ("What is the time limit for a Cedar job? Where do Cedar jobs go after repeated failures?", [("Cedar.pdf", 2, "90 seconds"), ("Cedar.pdf", 4, "dead-letter queue")]),
    ("Which priority does Cedar assign to new jobs? What button stops Cedar from picking up new jobs?", [("Cedar.pdf", 5, "normal"), ("Cedar.pdf", 7, "Pause")]),
    ("What does an Atlas subscription cost?", []),
    ("Does Atlas support fingerprint authentication?", []),
    ("How do I cancel my Beacon subscription?", []),
    ("Which countries host Beacon servers?", []),
    ("What is the phone number for Cedar support?", []),
    ("How much RAM does Cedar require?", []),
    ("Which operating systems can run Atlas?", []),
    ("Can I pay for Beacon using Bitcoin?", []),
    ("What is the warranty period for Cedar?", []),
    ("Who founded Atlas?", []),
]


def manuals():
    files = {}
    for name in ("Atlas", "Beacon", "Cedar"):
        buf = BytesIO()
        pdf = Canvas(buf)
        for product, title, body in PAGES:
            if product != name:
                continue
            pdf.setFont("Helvetica-Bold", 18)
            pdf.drawString(52, 760, f"{name}  /  {title}.")
            pdf.setFont("Helvetica", 12)
            for line, text in enumerate(wrap(body, 76)):
                pdf.drawString(52, 710 - 18 * line, text)
            pdf.showPage()
        pdf.save()
        files[f"{name}.pdf"] = buf.getvalue()
    return files
