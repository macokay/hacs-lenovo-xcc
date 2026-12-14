# Security

## Reporting a vulnerability

Please report privately: [open a private advisory](https://github.com/macokay/hacs-lenovo-xcc/security/advisories/new). Do not open a public issue.

- Expect a first answer within 7 days.
- A confirmed vulnerability is fixed in a new release as soon as possible, normally within 30 days.
- Please keep the vulnerability private until the fix is released, or for 90 days at most. The disclosure is then published as a GitHub security advisory, with credit to you if you want it.

## Supported versions

Only the latest release receives fixes. The project is under development.

## Security model

- The integration talks only to the XCC address you enter, over HTTPS. Nothing is sent to the cloud.
- Certificate checks are off by default, because an XCC ships with a self-signed certificate. Anyone who can intercept traffic on that network could then read the login. Keep the XCC on a management network, or install a trusted certificate and turn on **Verify SSL certificate**.
- Anyone who can control entities in your Home Assistant can shut the server down. Do not expose the power entities to voice assistants or shared dashboards.
- Commands that can lose data are disabled by default.

## Login

- Create a separate XCC account for Home Assistant with the **Operator** role, or **ReadOnly** if you only want sensors. Do not use the administrator account.
- Home Assistant stores the password in its config entry. The integration never logs it, and leaves it out of diagnostics.
- A rejected login is not tried again until you enter a new one, so the integration does not lock the account.

## Supply chain

- The integration has no dependencies outside Home Assistant.
- Actions are pinned to commit SHAs and updated by Dependabot.
