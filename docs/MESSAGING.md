# Email, SMS and contact checks

## Only real contact details

Every phone number and email address saved for a client, a client contact
or a staff member is checked by the server (and by the forms in the app):

- **Phone numbers** must be real, allocated numbers (Google libphonenumber
  rules). Local numbers like `0772 123456` are read as Ugandan
  (`PHONE_DEFAULT_REGION=UG`) and stored as `+256772123456`. A client's main
  number must be a **mobile**, because receipts are texted to it.
- **Email addresses** must be well formed, must not use a throwaway inbox
  service (mailinator, yopmail, ...), and the domain must exist and accept
  mail (DNS MX/A lookup, `EMAIL_DOMAIN_CHECK=True`). If DNS cannot be
  reached at all, the address is accepted and a warning is logged.

Contacts saved before these checks are not changed. To list the ones that
are not real (and reformat valid local numbers):

    python manage.py check_contacts            # report only
    python manage.py check_contacts --fix-format
    python manage.py check_contacts --dns      # also look up email domains

## What is sent, and when

Everything is sent the moment it happens, straight after the action is
saved, on a background thread (nobody waits for the provider).

| Event | Who | SMS | Email |
|---|---|---|---|
| Payment recorded | Client | Proof of payment, balance due | Same, if the client has an email |
| Payment confirmed | Client | Receipt number | Same |
| Invoice issued | Client | Amount and due date | Same |
| Client creates or resets a password | Client | 6-digit code, one try, hidden in **Sent SMS & Email** | No |
| Any staff notification (requisitions...) | Staff member | If priority is at least `NOTIFICATIONS_SMS_MIN_PRIORITY` (normal) | Always, if they have an email |

Staff can send a payment or invoice message again from the invoice page
(right: `finance.send_client_messages`). Directors, Admins and the Finance
Manager see every message in **Settings → Messages** (`system.view_outbox`).

## Setting up SMS

Choose a provider with `SMS_BACKEND` in `.env`. Until one is set, texts are
only written to the server log and the app shows them as "Logged only".

EgoSMS (Uganda):

    SMS_BACKEND=outbox.sms_backends.egosms.EgoSmsBackend
    EGOSMS_USERNAME=...            # API username: Comms > Settings > API Settings
    EGOSMS_PASSWORD=...            # API password (not the website login)
    EGOSMS_SENDER_ID=BusogaOne     # approved on your account; empty sends as "EgoSMS"
    EGOSMS_SANDBOX=False           # True: test platform, no real texts

Get the API username and password at https://comms.egosms.co after filling
in the one-time KYC form. Then send yourself a test:

    python manage.py send_test_sms 0772123456

It prints the provider's answer, e.g. "Wrong Username or Password." or
"Accepted. Reference: ... Cost: 35".

Twilio:

    SMS_BACKEND=outbox.sms_backends.twilio.TwilioSmsBackend
    TWILIO_ACCOUNT_SID=AC...
    TWILIO_AUTH_TOKEN=...
    TWILIO_FROM=+1...              # or TWILIO_MESSAGING_SERVICE_SID=MG...

## Setting up email

Fill in `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`
and `DEFAULT_FROM_EMAIL`. Until `EMAIL_HOST` is set, emails are recorded as
"Not sent: email is not set up".

## Retries

A failed send is tried again once straight away, then by

    python manage.py send_pending_messages            # from cron, every minute
    python manage.py send_pending_messages --every 60 # or as a long-running service

with growing gaps (1, 2, 5, 15, 30 minutes...) up to `OUTBOX_MAX_ATTEMPTS`
(5). With docker compose the `messages` service runs it for you.

## Switches

| Setting | Default | |
|---|---|---|
| `SMS_ENABLED` / `EMAIL_ENABLED` | True | Master switches |
| `CLIENT_SMS_ENABLED` / `CLIENT_EMAIL_ENABLED` | True | Messages to clients |
| `NOTIFICATIONS_SMS_ENABLED` / `NOTIFICATIONS_EMAIL_ENABLED` | True | Messages to staff |
| `NOTIFICATIONS_SMS_MIN_PRIORITY` | normal | low, normal, high or urgent |
| `SMS_STATION_NAME` | Busoga One FM | Name at the start of each SMS |
