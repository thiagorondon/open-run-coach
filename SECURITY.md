# Security and private data

Author: Thiago Rondon.

Do not attach personal FIT files, medical/training histories, Garmin passwords,
API keys, client secrets or callback URLs to public issues. Use synthetic reproductions.
For a vulnerability, use GitHub's private vulnerability reporting if the maintainer has
enabled it; otherwise request a private contact channel without disclosing exploit or
personal details publicly. No security-response SLA is promised by this community MVP.

The offline engine and explicit Garmin adapters have separate boundaries. Training
routes require a private, portal-verified contract. Credentials and athlete data belong
outside the source checkout. Local private files are not encrypted by this software.
The static Pages site never receives athlete uploads or application client secrets.
