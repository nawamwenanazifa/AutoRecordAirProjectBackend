# System users and administrators

Everyone who can sign in is listed under **People > System users**
(Director and System Administrator only). System administrators are shown
first.

## Who is a system administrator

The people who look after the software itself: the developer and whoever
maintains the system. Both have the **System Administrator** role; their
job title says which one they are. By default the role can create users,
reset passwords and change access rights, and it must use two-step
sign-in. It also has most of the station's own rights (clients, invoices,
salaries...). To narrow that, switch rights off for the role, or for one
person, in **Settings & Permissions**.

Give each administrator their own login. Never share one: the audit log
records who did what by login.

## Add one person

**System users > Add user**, or **Add administrator** for the developer and
the maintainer. Give them the username and password in person.

## Create a whole list at once

1. Copy [users.example.csv](users.example.csv) to `users.csv`, open it in
   Excel and put in the real people. The first four columns are required.
   Save it as *CSV UTF-8*.
2. Check it. Nothing is saved:

   ```bash
   python manage.py create_users users.csv --check
   ```

3. Create the logins:

   ```bash
   python manage.py create_users users.csv
   ```

   With Docker: `docker compose exec -T api python manage.py create_users - < users.csv`

Each person gets a random password, shown once. People who already have a
login are left as they are, so you can add to the list and run it again.

`users.csv` holds personal details: git ignores it, and it should be
deleted once the logins are created.

## A client's login

A registered client can create their own password: **Sign in > Registered
client? Create or reset your password**. They give their registered name and
phone number, and a code texted to that number proves it is them. After that
they sign in with the phone number or their username. This needs SMS to be set
up ([MESSAGING.md](MESSAGING.md)); until then the code is only written to the
server log. A blacklisted client, or one whose login staff removed, gets no code.

Staff can also do it for them. Open the client's page and press **Create login**, or use the terminal:

```bash
# A new client and their login
python manage.py create_client_login amina --password "..." --name "Amina Nakato" --phone 0772123456

# A login for a client already in the system (the code is on their page)
python manage.py create_client_login amina --password "..." --client CLI-...
```

Run it again with the same username to set a new password.

## When someone leaves

Use **Remove access** (they stay on the staff list) or **Deactivate** (they
no longer work here). Both sign them out everywhere at once.
