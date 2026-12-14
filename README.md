<p align="center">
  <img src="custom_components/lenovo_xcc/brand/icon.png" alt="Lenovo XClarity Controller" width="120" />
</p>

<h1 align="center">Lenovo XClarity Controller</h1>

<p align="center">
  Monitor and control a Lenovo ThinkSystem server in Home Assistant through its built-in XClarity Controller (XCC). Local only, with nothing installed on the server.
</p>

<p align="center">
  <a href="https://www.home-assistant.io/integrations/marketplace/"><img src="https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg" alt="Home Assistant Marketplace: custom repository" /></a>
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
| Home Assistant | 2026.11 or newer, where the built-in Marketplace replaced HACS |
| Server | Lenovo ThinkSystem with an XCC. Tested on ThinkSystem ST250 V2, XCC firmware 5.11 |
| XCC account | Role **Operator**. A **ReadOnly** account gives sensors, but no control |

---

<!-- ha-marketplace:exclude-start -->
## Installation

### Automatic — via the Marketplace

1. In Home Assistant, go to **Settings → Marketplace**.
2. Select **Add from link** in the upper right corner.
3. Enter `https://github.com/macokay/hacs-lenovo-xcc` and select **Add**. Home Assistant asks you to connect a GitHub account the first time.
4. Open **Lenovo XClarity Controller** in the list and select **Install**.
5. Restart Home Assistant.

### Manual

1. Download the latest release from [GitHub Releases](https://github.com/macokay/hacs-lenovo-xcc/releases).
2. Copy the `custom_components/lenovo_xcc` folder to your `config/custom_components/` directory.
3. Restart Home Assistant.

---
<!-- ha-marketplace:exclude-end -->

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

Only the most important entities are enabled at first. Turn on the others under **Settings → Devices & services → Entities**. `N` is a number, so there is one entity for each part in your server.

**Sensors**

| Entity | Unit | Enabled | Description |
|---|---|---|---|
| Power | W | Yes | Power use of the whole server |
| Energy | kWh | Yes | Energy total, for the Energy dashboard |
| CPU N temperature | °C | Yes | Processor temperature |
| Active events | | Yes | Number of open faults on the XCC, with the messages as an attribute |
| Power-on time | h | Yes | Hours the server has been on |
| XCC password expires | | Yes | When the password of the XCC account expires |
| CPU power | W | | Power use of the processor |
| Memory power | W | | Power use of the memory |
| Intake air temperature | °C | | Air going into the server, with the warning limits as attributes |
| *Part* temperature | °C | | Other temperatures that the server reports |
| CPU N distance to throttling | °C | | Degrees below the point where the CPU slows down, as a negative number |
| Fan N speed | rpm | | Fan speed |
| System board 3.3V, 5V and 12V voltage | V | | Voltages on the system board |
| CMOS battery voltage | V | | The battery on the system board |
| Power supply N input power | W | | Power drawn from the outlet |
| Power supply N output power | W | | Power delivered to the server |
| Power supply N input voltage | V | | Mains voltage |
| Power supply N efficiency | % | | Output compared with input |
| Drive N temperature | °C | | Only drives whose storage controller reports it |
| Drive N life left | % | | Remaining SSD life, when the storage controller reports it |
| Network port N speed | Gbit/s | | Link speed, 0 without a cable |
| Last event | | | Newest message in the XCC event log |
| System status | | | How far the server is in its start-up |
| Restarts | | | Number of server restarts |
| XCC firmware | | | Version, with the release date as an attribute |
| UEFI firmware | | | Version, with the release date as an attribute |
| LXPM firmware | | | Version, with the release date as an attribute |

**Binary sensors**

| Entity | Enabled | Description |
|---|---|---|
| Server | Yes | On while the server is running |
| Hardware | Yes | On when any part has a problem, with the parts in the `failed_parts` attribute |
| Power supply redundancy | | On when the server has lost its spare power supply |
| Power supply N | | Problem with this power supply |
| Fan N | | Problem with this fan |
| Drive N | | Problem, or a predicted failure. Model, serial number, firmware and size are attributes |
| Memory module N | | Problem with this memory module |
| CPU N | | Problem with this processor |
| Storage controller *name* | | Problem with this controller |
| Network port N | | On when a cable is connected |

**Controls and events**

| Entity | Type | Enabled | Description |
|---|---|---|---|
| Power | Switch | Yes | Turns the server on, or shuts it down cleanly |
| Restart | Button | Yes | Restarts the server cleanly |
| Restart XCC | Button | Yes | Restarts only the XCC. The server keeps running |
| Identify light | Select | Yes | The blue light that helps you find the server: off, on or blinking |
| Next boot | Select | Yes | What the server starts from next time only |
| Event log | Event | Yes | Fires for each new log entry: `info`, `warning` or `critical`, with message, code and time |
| Force power off | Button | | Cuts the server off at once |
| Force restart | Button | | Restarts at once |
| Send NMI | Button | | Makes the operating system write a crash dump |
| AC power cycle | Button | | Cuts and restores all power inside the server |

Turning the power switch off, and the **Restart** button, ask the operating system to stop cleanly. The disabled buttons act at once and can lose data.

The language of the entity names, Danish or English, is chosen during setup and can be changed under **Reconfigure**. The system language of Home Assistant is preselected, or English if it is not supported. Settings pages and states follow the language of each user.

---

## Updating

**Via the Marketplace:** New versions appear under **Settings → Updates**. Restart Home Assistant after the update.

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

More: [field report](docs/field-report.md), [CHANGELOG](docs/CHANGELOG.md), [contributing](.github/CONTRIBUTING.md), [security](.github/SECURITY.md).

---

## License

&copy; 2026 Mac O Kay. Licensed under the MIT License. See [LICENSE](LICENSE) for details.
