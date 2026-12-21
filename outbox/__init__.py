"""outbox — every email and SMS the system sends, sent the moment it happens.

Messages are stored first (so staff can see what went out, and failures
are retried), then delivered straight after the database transaction
commits, on a background thread so nobody waits for the provider.
"""
