<p align="center">
  <img src="custom_components/lenovo_xcc/brand/icon.png" alt="Lenovo XClarity Controller" width="120" />
</p>

<h1 align="center">Lenovo XClarity Controller</h1>

<p align="center">
  Monitor and control a Lenovo ThinkSystem server in Home Assistant through its built-in XClarity Controller (XCC). Local only, with nothing installed on the server.
</p>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-orange.svg" alt="HACS Custom" /></a>
  <a href="https://github.com/macokay/hacs-lenovo-xcc/releases"><img src="https://img.shields.io/github/v/release/macokay/hacs-lenovo-xcc" alt="GitHub release" /></a>
  <a href="https://github.com/macokay/hacs-lenovo-xcc/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License" /></a>
</p>

<p align="center">
  <a href="https://www.buymeacoffee.com/macokay"><img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-%23FFDD00.svg?logo=buy-me-a-coffee&logoColor=black" alt="Buy Me A Coffee" /></a>
</p>

---

## Features

- Power use for the whole server, the CPU and the memory, plus an energy total for the Energy dashboard
- Temperatures, fan speeds, voltages and power supply readings
- Temperature and remaining life for each drive, when the storage controller reports them
- One hardware sensor that turns on when any part has a problem, and names the part. Sensors per part are available too
- The XCC event log as an event entity, so automations can react to new warnings
- A power switch and restart buttons that work even when the operating system has crashed
- Control of the blue identify light and of what the server boots from next time
- Firmware versions, network link status and the date the XCC password expires
- Danish and English translations

---

## Requirements

| Requirement | Version / Details |
|---|---|
| Home Assistant | 2025.8 or newer |
| Server | Lenovo ThinkSystem with an XCC. Tested on ThinkSystem ST250 V2, XCC firmware 5.11 |
| XCC account | Role **Operator**. A **ReadOnly** account gives sensors, but no control |

---

## Installation

### Automatic — via HACS

1. Open **HACS** in Home Assistant.
2. Go to **Integrations** → three-dot menu (⋮) → **Custom repositories**.
3. Add `https://github.com/macokay/hacs-lenovo-xcc` as **Integration**.
4. Search for **Lenovo XClarity Controller** and click **Download**.
5. Restart Home Assistant.

### Manual

1. Download the latest release from [GitHub Releases](https://github.com/macokay/hacs-lenovo-xcc/releases).
2. Copy the `custom_components/lenovo_xcc` folder to your `config/custom_components/` directory.
3. Restart Home Assistant.

---

## Configuration

1. Create an account for Home Assistant on the XCC web page under **BMC Configuration → User/LDAP**.
2. Log in to the XCC web page once with the new account. The XCC makes new accounts change their password first.
3. In Home Assistant, go to **Settings → Devices & Services → Add Integration** and search for **Lenovo XClarity Controller**.

| Field | Description |
|---|---|
| IP address or hostname | Address of the XCC, not of the server's operating system |
| Username and password | The account from step 1 |
| Verify SSL certificate | Leave off if the XCC uses its own self-signed certificate |
| Language of entity names | Danish or English |

The address, login and language can be changed later under **⋮ → Reconfigure**. The update interval can be changed under **Configure**. The default is 30 seconds. Drives, memory, network ports and firmware are read every 15 minutes.

---

## Data

### Entities

Only the most important entities are enabled at first. Turn on the others under **Settings → Devices & Services → Entities**.

| Type | Enabled by default | Disabled by default |
|---|---|---|
| Sensor | Power, energy, CPU temperature, active events, power-on time, XCC password expiry | CPU and memory power, other temperatures, fans, voltages, power supply readings, drive temperature and life left, network speed, last event, system status, restarts, firmware versions |
| Binary sensor | Server running, hardware problem | Power supply redundancy, one problem sensor per part, network link |
| Event | Event log (`info`, `warning`, `critical`) with message, code and time | |
| Switch | Power | |
| Button | Restart, restart XCC | Force power off, force restart, send NMI, AC power cycle |
| Select | Identify light, next boot | |

Turning the power switch off, and the **Restart** button, ask the operating system to stop cleanly. The disabled buttons act at once and can lose data.

The language of the entity names, Danish or English, is chosen during setup and can be changed under **Reconfigure**. The system language of Home Assistant is preselected, or English if it is not supported. Settings pages and states follow the language of each user.

---

## Updating

**Via HACS:** HACS will notify you when an update is available. Click **Update** on the integration card.

**Manual:** Replace the `custom_components/lenovo_xcc` folder with the new version and restart Home Assistant.

---

## Known Limitations

- XCC passwords expire after 90 days by default. Use the **XCC password expires** sensor for a reminder, or change the rule on the XCC.
- The energy total is calculated from the power readings. Use while Home Assistant is off is not counted.
- Drives on the onboard SATA controller report health, but neither temperature nor wear.
- Tested on one ThinkSystem ST250 V2 with XCC firmware 5.11. Other models are not verified
- Shutting down and restarting the server from Home Assistant is tested against a simulated XCC, not yet on a real server
- Power limits, RAID setup, firmware updates and the remote console are not included. Use the XCC web page.

---

## Credits

Uses the [Redfish REST API](https://pubs.lenovo.com/xcc-restapi/) of the XClarity Controller. Not affiliated with Lenovo.

More: [CHANGELOG](docs/CHANGELOG.md), [contributing](.github/CONTRIBUTING.md), [security](.github/SECURITY.md).

---

## License

&copy; 2026 Mac O Kay. Licensed under the MIT License. See [LICENSE](LICENSE) for details.
