# Temporary reviewer access

Status: deployed and verified.

URL: https://signflow.apratim-bajpai.com:8443

Username: reviewer@signflow.example

The username is an identifier, not a mailbox. A permanent generated password is stored privately under the ignored infrastructure output folder and supplied separately to the owner.

Access ends after September 16, 2026 in America/New_York. The exact cutoff is September 17 at 00:00 EDT, equivalent to 04:00 UTC.

## Isolation and expiry

The reviewer deployment has its own Cognito pool, project table, task role, and containers. It requires the provided username and password without an authenticator prompt. Public registration is disabled. The owner login continues to require its existing authentication settings.

The frontend and backend enforce the cutoff on protected requests, including requests using an existing login session. An enabled AWS EventBridge Scheduler task also disables the reviewer account at the cutoff.

IAM simulation confirmed that the reviewer task can read its demo table and is denied access to the owner project table.

## Verification

1. All 77 backend tests passed, including expiry boundary and existing client checks.
2. Frontend type checking and production build passed.
3. The built frontend returned HTTP 410 for pages and API paths after expiry while keeping its health endpoint available.
4. The AWS stack completed successfully.
5. A fresh browser login required no MFA setup or password reset.
6. The deployed app extracted 20 rows containing 211 panels, calculated 24 sheets with the default allowances, and exported a CSV.
7. The verification project was deleted after testing.

The public blog is still a draft. Credentials should be supplied through the private submission access instructions rather than included in that article.
