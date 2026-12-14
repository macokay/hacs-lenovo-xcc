# Field report: the first day on a live server

One ThinkSystem ST250 V2 with XCC firmware 5.11, used as a home server. The integration was installed on 14 December 2026. This is what we learned on the first day. The report grows when something worth telling happens.

## Getting the numbers in

The server was only a few days old in this home, and its XCC was a web page nobody would open every day. The XCC has a complete Redfish API, so everything on that page can be read from Home Assistant.

It is a slow little computer, though. One request takes 0.3 to 0.8 seconds. Asking for a whole list in one go took 13 seconds, and a deeper request never came back within 40. So the integration asks for one thing at a time. Power, temperatures and events take 2 to 3 seconds every 30 seconds. Drives, memory and firmware take about 8 seconds every 15 minutes.

## 65 sensors were too many

The first version turned everything on, and the device page showed 65 sensors. All of them were correct, and nobody could see what mattered.

Now 8 are on from the start. To make that safe, the `Hardware` sensor looks at every part, also those whose own sensor is turned off, and names the one that has a problem. The other sensors are still there when you need them.

## What the numbers said

- The server uses about 66 W with four containers running. The CPU is at 32 °C.
- The load is shared almost equally: 32 W on one power supply and 34 W on the other.
- The UPS in the same house delivers 32 W. That suggests that only one of the two power supplies is plugged into it. It is not checked yet.
- Four of the eight drives sit on the onboard SATA controller. They report that they are healthy, but not their temperature or wear.

## The password that would have stopped it all

The XCC gives every new account a password that lasts 90 days. When it runs out, the integration can no longer log in, and the sensors stop. Without a warning, that would have looked like a fault in the middle of March.

The expiry date is therefore a sensor, and an automation sends a push message every morning for the last seven days, until the password is changed. It also covers the case where the warning was missed: if the sensor has been gone for more than three hours, the message says that the password may have expired.

When it is time:

1. Change the password on the XCC web page.
2. In Home Assistant, open the integration and choose **Reconfigure**. Enter the new password there.

If the password does run out, the integration asks for a new one and does not keep trying the old one. An XCC locks an account after too many failed logins.

## Example automations

Replace `notify.mobile_app_your_phone` with your own phone, and the entity ids with yours.

The password reminder that runs on this server, here in English:

```yaml
- alias: Server - XCC password expires soon
  triggers:
    - trigger: time
      at: "10:00:00"
  conditions:
    - condition: template
      value_template: >-
        {% set sensor = 'sensor.thinksystem_st250_v2_xcc_password_expires' %}
        {% set expires = as_datetime(states(sensor), none) %}
        {% if expires %}
          {{ (expires - now()).total_seconds() < 8 * 86400 }}
        {% else %}
          {{ (now() - states[sensor].last_changed).total_seconds() > 3 * 3600 }}
        {% endif %}
  actions:
    - variables:
        expires: "{{ states('sensor.thinksystem_st250_v2_xcc_password_expires') }}"
    - action: notify.mobile_app_your_phone
      data:
        title: "Server: change the password"
        message: >-
          {% set date = as_datetime(expires, none) %}
          {% if date is none %}
            The server does not answer. The password may have expired.
          {% elif date < now() %}
            The password has expired.
          {% else %}
            The password expires in {{ ((date - now()).total_seconds() / 86400) | int }} days.
          {% endif %}
        data:
          tag: xcc_password
  mode: single
```

A message when a part fails. This one is an idea and has not run here yet:

```yaml
- alias: Server - hardware problem
  triggers:
    - trigger: state
      entity_id: binary_sensor.thinksystem_st250_v2_hardware
      from: "off"
      to: "on"
  actions:
    - action: notify.mobile_app_your_phone
      data:
        title: Server problem
        message: >-
          {{ state_attr('binary_sensor.thinksystem_st250_v2_hardware', 'failed_parts')
             | join(', ') or 'See the event log on the XCC.' }}
  mode: single
```

## Still open

- Shutting down and starting the server from Home Assistant is only tested against a simulated XCC. The identify light and the power-on command are tested on the real one.
- No hardware fault has happened yet, so the `Hardware` sensor has only been tested with made-up faults.
- The first real password change is due in March 2027.
