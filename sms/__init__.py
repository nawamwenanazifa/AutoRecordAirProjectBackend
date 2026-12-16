"""sms — text messages to clients (payment receipts, invoices).

Every message is stored as an ``SmsMessage`` row first, then handed to
the configured backend (``settings.SMS_BACKEND``) right after the
business transaction commits. A failed send never breaks the payment or
invoice it belongs to: the row is marked failed and
``manage.py send_pending_sms`` retries it.
"""
