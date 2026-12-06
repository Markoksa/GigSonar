# Security

GigSonar is a local, single-user tool. It has no login, so do not expose it to the public internet without your own authentication in front.

- Secrets (Telegram bot token, Discord webhook) belong in `.env`, never in the database or the repo.
- If you find a security problem, please open a private security advisory on GitHub instead of a public issue.
- If you ever commit a token by mistake, revoke it in @BotFather (`/revoke`) right away.
