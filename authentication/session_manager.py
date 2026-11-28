"""Revocable server-side sessions; only token hashes are stored."""


class SessionManager:
    def __init__(self, repository):
        self.repository = repository

    def issue(self, user_id, *, now=None):
        return self.repository.create_session(user_id, now=now)

    def identify(self, token, *, now=None):
        return self.repository.current_user(token, now=now)

    def revoke(self, token):
        self.repository.revoke_session(token)
