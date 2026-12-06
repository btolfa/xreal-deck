# Spec Delta

## Purpose

Lets the Steam Deck user see and change XREAL One Pro settings (brightness, dimmer, spatial mode, stabilizer) from
the Quick Access Menu over the glasses' control channel, without using the glasses' button menu.

## ADDED Requirements

### Requirement: Connection state

The plugin SHALL connect to the glasses' control channel at 169.254.2.1:52999 when the panel opens and SHALL show
whether the glasses are connected. When not connected, every control SHALL be disabled.

#### Scenario: Glasses plugged in

- **WHEN** the user opens the panel while the glasses are plugged in and their USB network link is up
- **THEN** the panel shows "Connected" and enables the controls

#### Scenario: Glasses not plugged in

- **WHEN** the user opens the panel and the control channel does not accept a connection within 2 seconds
- **THEN** the panel shows "Not connected" and every control is disabled

#### Scenario: Glasses unplugged while connected

- **WHEN** the connection drops while the panel is open
- **THEN** the panel shows "Not connected" and disables the controls

### Requirement: Device info

On connect the plugin SHALL read and show the glasses' firmware version and device id.

#### Scenario: Info shown after connect

- **WHEN** the plugin connects to the glasses
- **THEN** the panel shows the firmware version and the device id returned by the glasses

### Requirement: Current settings readback

On connect and on every panel open, the plugin SHALL read the current spatial mode and stabilizer state from the
glasses and show them, so changes made with the glasses' buttons are reflected.

#### Scenario: Spatial mode changed on the glasses

- **GIVEN** the user switched spatial mode with the glasses' buttons
- **WHEN** the user opens the panel
- **THEN** the panel shows the spatial mode the glasses report

### Requirement: Write-only settings show last value set

Brightness and dimmer SHALL show the value the plugin last set successfully on the connected glasses and SHALL show
no value after a new connection until the user sets one, because no getter is known for them.

#### Scenario: Fresh connection

- **WHEN** the plugin connects to the glasses
- **THEN** the brightness and dimmer controls show no selected value

#### Scenario: After a successful set

- **WHEN** the user sets brightness to 6 and the glasses accept it
- **THEN** the brightness control shows 6

### Requirement: Change a setting

The plugin SHALL let the user set brightness (0-9), dimmer (clear, shade, theatre), spatial mode (Anchor, Follow,
Side View, UltraWide) and stabilizer (on, off). A change counts as applied only when the glasses answer with status 0.

#### Scenario: Glasses accept the change

- **WHEN** the user selects dimmer "shade" and the glasses answer with status 0
- **THEN** the panel shows "shade" as the current dimmer

#### Scenario: Glasses reject the change

- **WHEN** the glasses answer a set request with a non-zero status
- **THEN** the panel shows an error with that status, keeps the previous value, and does not retry

#### Scenario: Glasses do not answer

- **WHEN** the glasses do not answer a request within 2 seconds
- **THEN** the panel shows a timeout error, keeps the previous value, and does not retry

### Requirement: Command allow-list

The plugin SHALL send only the getters and setters this spec names. It SHALL NOT send any command that updates or
flashes firmware, MCU or DSP, nor any other command, whatever the input.

#### Scenario: Only listed commands on the wire

- **WHEN** the user exercises every control in the panel
- **THEN** every request sent to port 52999 uses a msg_id from the allow-list

### Requirement: Unsolicited events do not break requests

Events the glasses send on their own (key presses, temperature) SHALL NOT be taken as the answer to a pending request.

#### Scenario: Key event arrives while waiting for an answer

- **WHEN** a key-state event arrives between a set request and its answer
- **THEN** the set request completes with the glasses' actual answer
