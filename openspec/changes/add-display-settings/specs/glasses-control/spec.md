# Spec Delta

## ADDED Requirements

### Requirement: Colour temperature

The plugin SHALL let the user set the display colour temperature to one of the glasses' levels (0 warmest to 8
coolest) and SHALL show the level the glasses report. A change counts as applied only when the glasses answer with
status 0.

#### Scenario: Warmer picture

- **WHEN** the user moves the colour temperature slider from level 4 to level 2 and the glasses answer with status 0
- **THEN** the picture in the glasses turns warmer and the panel shows level 2

#### Scenario: Colour temperature changed on the glasses

- **GIVEN** the user changed colour temperature in the glasses' own menu
- **WHEN** the user opens the panel
- **THEN** the panel shows the level the glasses report

### Requirement: UltraWide

The plugin SHALL let the user switch UltraWide off or to the format 21:9, 16:18 or 32:9 while spatial mode is Anchor,
and SHALL show whether UltraWide is on and in which format, as the glasses report. UltraWide SHALL be shown on top of
spatial mode Anchor, not as a spatial mode. The plugin SHALL send only format values observed on the glasses for these
three formats.

#### Scenario: Turn UltraWide on in Anchor

- **GIVEN** spatial mode is Anchor and UltraWide is off
- **WHEN** the user selects UltraWide 21:9 and the glasses answer with status 0
- **THEN** the glasses show UltraWide 21:9, and the panel shows spatial mode Anchor and UltraWide 21:9

#### Scenario: Switch to 32:9 in UltraWide

- **GIVEN** UltraWide is on with format 21:9
- **WHEN** the user selects 32:9 and the glasses answer with status 0
- **THEN** the virtual screen becomes 32:9 and the panel shows UltraWide 32:9

#### Scenario: UltraWide disabled outside Anchor

- **GIVEN** spatial mode is Follow
- **WHEN** the user opens the panel
- **THEN** the UltraWide control is disabled and no UltraWide request is sent

#### Scenario: Follow from UltraWide

- **GIVEN** UltraWide is on
- **WHEN** the user selects spatial mode Follow
- **THEN** UltraWide turns off, the glasses switch to Follow, and the panel shows Follow with UltraWide off

### Requirement: Wear detection

The plugin SHALL let the user switch the glasses' wear detection (proximity sensor) on and off and SHALL show the
state the glasses report.

#### Scenario: Wear detection off

- **WHEN** the user switches wear detection off and the glasses answer with status 0
- **THEN** the panel shows wear detection off, and the display stays on when the glasses are taken off

### Requirement: Sleep timer

The plugin SHALL let the user choose the glasses' sleep timer from the levels the glasses offer, labelled with their
durations, and SHALL show the level the glasses report.

#### Scenario: Longer sleep timer

- **WHEN** the user moves the sleep timer slider to a longer duration and the glasses answer with status 0
- **THEN** the panel shows that duration, and the glasses' own menu shows the same

### Requirement: Recenter

The plugin SHALL offer a recenter button that tells the glasses to recenter the virtual screen in front of the
wearer. It SHALL be disabled when not connected. A failure SHALL be shown like a rejected setting.

#### Scenario: Recenter in Anchor

- **GIVEN** spatial mode is Anchor and the wearer has turned their head away from the screen
- **WHEN** the user presses Recenter and the glasses answer with status 0
- **THEN** the virtual screen moves to where the wearer is looking

#### Scenario: Recenter rejected

- **WHEN** the glasses answer the recenter request with a non-zero status
- **THEN** the panel shows an error with that status and does not retry

## MODIFIED Requirements

### Requirement: Change a setting

The plugin SHALL let the user set brightness (0-9), dimmer (clear, shade, theatre), spatial mode (Anchor, Follow,
Side View) and stabilizer (on, off). A change counts as applied only when the glasses answer with status 0.
Changes SHALL be sent one at a time, in the order the user made them. A spatial mode or UltraWide change that the
glasses answer with status 5001 (busy after a display change) SHALL be sent again until it is accepted or 8 seconds
have passed; no other request is sent again.

#### Scenario: Glasses accept the change

- **WHEN** the user selects dimmer "shade" and the glasses answer with status 0
- **THEN** the panel shows "shade" as the current dimmer

#### Scenario: Glasses reject the change

- **WHEN** the glasses answer a set request with a non-zero status other than a display change's 5001
- **THEN** the panel shows an error with that status, keeps the previous value, and does not retry

#### Scenario: Glasses busy after a display change

- **GIVEN** UltraWide is on
- **WHEN** the user selects Follow and the glasses answer the spatial mode request with 5001 for 3 seconds
- **THEN** the plugin sends it again until the glasses answer with status 0, and the panel shows Follow

#### Scenario: Slider dragged across several values

- **WHEN** the user drags the colour temperature slider from 2 to 6
- **THEN** the glasses end on level 6, the value the panel shows

#### Scenario: Glasses do not answer

- **WHEN** the glasses do not answer a request within 2 seconds
- **THEN** the panel shows a timeout error, keeps the previous value, and does not retry

### Requirement: Current settings readback

On connect and on every panel open, the plugin SHALL read the current brightness, dimmer, spatial mode, stabilizer,
colour temperature, UltraWide, wear detection and sleep timer from the glasses and show them, so changes made
with the glasses' buttons are reflected.

#### Scenario: Spatial mode changed on the glasses

- **GIVEN** the user switched spatial mode with the glasses' buttons
- **WHEN** the user opens the panel
- **THEN** the panel shows the spatial mode the glasses report

### Requirement: Command allow-list

The plugin SHALL send only the getters, setters and the recenter action this spec names. It SHALL NOT send any
command that updates or flashes firmware, MCU or DSP, nor one that writes calibration or configuration data, nor any
other command, whatever the input.

#### Scenario: Only listed commands on the wire

- **WHEN** the user exercises every control in the panel
- **THEN** every request sent to port 52999 uses a msg_id from the allow-list
