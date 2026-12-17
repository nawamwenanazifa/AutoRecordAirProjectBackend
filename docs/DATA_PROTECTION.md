# Data protection: how AutoRecords Air meets Uganda's Data Protection and Privacy Act

The system holds personal data about staff (pay, attendance, leave,
reviews) and clients (contacts, phone numbers, addresses). Uganda's
**Data Protection and Privacy Act, 2019** and the **Data Protection and
Privacy Regulations, 2021** apply to the station as the *data collector
and controller*. This page lists what the system does, what the station
must do itself, and the procedures to follow.

> This is a practical guide, not legal advice. Confirm the paperwork
> (registration, fees, deadlines) with the Personal Data Protection
> Office (PDPO, under NITA-U) or a lawyer.

## 1. What the station must do (not software)

| Obligation | Act | Action |
|---|---|---|
| **Register** as a data collector/controller with the PDPO | s.29 | Register with the PDPO (through its online portal) and renew as required. Unregistered organisations are being pursued. |
| **Appoint a Data Protection Officer** | s.6 | Name one person (it can be an existing manager) as DPO. They own this page, the requests below and the breach procedure. |
| **Tell people what you collect and why** | s.13 | Show the privacy notice (built into the app at `/privacy`, see section 4) and give it to new staff and clients. Fill in the DPO's contact details. |
| **Agreements with processors** | s.21 | Have written terms with anyone who handles the data for you: hosting provider, email provider, Sentry if used, backup storage. |
| **Data stored outside Uganda** | s.19 | If the server, backups, email or Sentry are outside Uganda, make sure that country has adequate protection or that the person has consented. Hosting in Uganda avoids the question. |
| **Report breaches** | s.23 | Follow section 6 below. |

## 2. What personal data the system holds

| Data | About | Where | Who can see it | Kept for |
|---|---|---|---|---|
| Name, email, phone, employee ID, job title, nationality, role, department | Staff | `accounts.User` | HR, Director; the person themself | While employed + 7 years |
| Sign-in details (username, password hash, two-step secret, recovery-code hashes) | System users | `accounts` | Nobody can read them; Director can reset | While they have access |
| Attendance (date, clock-in/out, late, notes) | Staff | `hr.Attendance` | HR, Director, the person | 7 years (employment records) |
| Leave requests and reasons | Staff | `hr.Leave` | HR, approvers, the person | 7 years |
| Salary structure, payroll lines (gross, NSSF, PAYE, net) | Staff | `hr.SalaryStructure`, `hr.PayrollLine` | HR, Finance, Director, the person | 7 years (tax law requires at least 5) |
| Performance reviews | Staff | `hr.PerformanceReview` | HR, Director, the person | 7 years |
| Internal messages and attachments | Staff | `messaging` | Sender and recipients | Until deleted by users |
| Notifications | Staff | `notifications` | The person | Read ones: **180 days**, then deleted automatically |
| Activity log (what was changed, when, from which internet address) | Staff | `logs.StaffActivityLog` | Director, Admin | **365 days**, then deleted automatically |
| Audit log (who did what to which record) | Staff | `core.AuditLog` | Director, Admin | Kept: it cannot be edited or deleted, and is the accountability record the Act expects |
| Client and contact names, phone, email, address | Clients | `clients` | Sales, Finance, Front desk, Director | While a client + 7 years after the last invoice |
| Invoices, payments, receipts, purchase orders | Clients | `finance` | Finance, Director | 7 years (tax law) |
| Uploaded documents (receipts, proofs, requisition documents) | Both | Media storage | Whoever can see the record they belong to | As the record |

The **7 years** above is a suggested period that covers the Income
Tax Act's minimum of 5 years for records. The station's DPO should
confirm or change it.

## 3. How the system protects the data

- **Access control:** every screen and API call is checked against the
  person's role and personal rights on the server. Employees without
  system access cannot sign in.
- **Sign-in:**
  - Passwords are at least 10 characters and checked against common ones.
  - Accounts lock after 5 wrong passwords.
  - Two-step sign-in is required for Director, Station Manager, Admin, Finance, Accountant and HR.
  - The long-lived sign-in token is kept in an HttpOnly cookie that page scripts cannot read.
- **In transit:** HTTPS only, HSTS, and secure cookies.
- **Files:** uploads are type- and size-checked and stored under random names. They are only downloadable through 10-minute links given to people who can see the record.
- **Audit:** sign-ins, lockouts, password and two-step changes, access grants, data exports and retention runs are all written to an audit log that cannot be edited.
- **Backups:** nightly, checksummed and restore-tested (`docs/BACKUPS.md`). Backups contain personal data: encrypt off-site copies and limit who can read them.
- **Minimisation:** the activity log records the real client address only as reported by our own proxy, so a forged address is never stored. Old activity and notifications are deleted on schedule.

## 4. Privacy notice

The web app has a public page at **`/privacy`**, linked from the sign-in
page. Before go-live, the DPO edits
`src/features/legal/pages/PrivacyNoticePage.jsx` in the frontend
repository to add the DPO's name and contact details, and to confirm
the retention periods.

## 5. Requests from people about their data

People may ask what data is held about them (s.24), and ask for it to be
corrected or deleted (s.16). Respond promptly, and log every request
(date, person, what was asked and what was done).

**Access, self-service:** any signed-in user can download everything the
system holds about them:
`GET /api/v1/auth/me/personal-data/` (a JSON file).

**Access, by the Director or Admin for someone else** (for example, a
former employee or a client contact who writes in):
`GET /api/v1/users/{id}/personal-data/`.
The download covers the person's profile, attendance, leave, salary and
payroll, reviews, messages, notifications, activity log and audit trail.
Every export is itself recorded in the audit log.

**Correction:** HR or the Director edits the record in the app. The
change is audit-logged.

**Deletion:** remove the person's system access, so they can't sign in
and their rights are cleared. Personal records that tax or employment law
requires (payroll, invoices) must be kept until their retention period
ends, and the person should be told this. Other data can then be
deleted by the DPO.

## 6. If there is a data breach

A breach means personal data was lost, stolen, or seen or changed by
someone not allowed to. Examples: a stolen laptop with a backup, a
leaked password, or a hacked server.

1. **Contain it:**
   - Revoke the affected accounts' access (Remove access on their staff record). This signs them out everywhere.
   - Reset their passwords and two-step sign-in.
   - Change `SECRET_KEY` and the database password if the server is affected. Changing `SECRET_KEY` signs out every user.
2. **Find out what happened:**
   - Check the audit log and the staff activity log in the app for what was viewed, changed or exported.
   - Check the server logs (`docker compose logs`).
3. **Notify the PDPO immediately**, as s.23 requires. Say what happened, what data and how many people are affected, and what you have done. The PDPO decides whether the affected people must be told and how. Follow its instructions.
4. **Write it down:** keep a record of the breach, its effects and the remedial action.
5. **Fix the cause**, then restore from a backup taken before the breach if data was altered (`docs/BACKUPS.md`).

## 7. Routine jobs

Add these to the server's crontab next to the backup job:

```cron
# Weekly, Sunday 03:00: delete data past its retention period.
0 3 * * 0 cd /srv/autorecords/autorecordairprojectbackend && docker compose exec -T api python manage.py apply_retention
```

`python manage.py apply_retention --dry-run` shows what would be
deleted without deleting it. The periods are set with
`ACTIVITY_LOG_RETENTION_DAYS` (default 365) and
`NOTIFICATION_RETENTION_DAYS` (default 180).

## 8. When developers add features

- A new model that stores data about a person goes into `SOURCES` in
  `accounts/services/personal_data.py`. A test fails until it is either
  exported or deliberately listed as not personal.
- Add it to the table in section 2 with who can see it and how long it is kept.
- Collect only what the feature needs.
