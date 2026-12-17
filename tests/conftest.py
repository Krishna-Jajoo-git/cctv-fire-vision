import os

# Tests must not write alerts into the real outputs folder or send notifications.
os.environ["ALERT_STORE"] = "memory"
os.environ.pop("ALERT_WEBHOOK_URL", None)
