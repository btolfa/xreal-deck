# Spec Delta

## MODIFIED Requirements

### Requirement: Partial profiles

A profile SHALL hold a value only for the settings it names: any of brightness, dimmer, colour temperature,
stabilizer, UltraWide format, spatial mode. Applying it SHALL leave every other setting unchanged. Profiles saved
before colour temperature and UltraWide format existed SHALL keep working unchanged.

#### Scenario: Native leaves brightness alone

- **GIVEN** the user set brightness to 7
- **WHEN** the user applies "Native"
- **THEN** only spatial mode is sent and brightness stays 7

#### Scenario: Older profile without the new settings

- **GIVEN** a profile saved with only brightness, dimmer, spatial mode and stabilizer
- **WHEN** the user applies it
- **THEN** those four settings are sent and colour temperature and UltraWide format stay as they were

### Requirement: Apply a profile

Applying a profile SHALL set its values on the glasses in the order dimmer, brightness, colour temperature,
stabilizer, UltraWide format, spatial mode, and SHALL stop at the first setting the glasses reject or do not answer,
reporting which settings were applied and which failed.

#### Scenario: All settings accepted

- **WHEN** the user applies "XRGaming" and the glasses accept every setting
- **THEN** the panel shows spatial mode Follow, stabilizer off, and "XRGaming" as the last applied profile

#### Scenario: A setting is rejected

- **WHEN** the glasses reject the stabilizer setting while "XRGaming" is applied
- **THEN** the plugin does not send spatial mode, and the panel names stabilizer as failed with the glasses' status

#### Scenario: UltraWide profile opens in its format

- **GIVEN** a profile with UltraWide format 32:9 and spatial mode UltraWide
- **WHEN** the user applies it
- **THEN** the format is sent before spatial mode and the virtual screen opens in 32:9

#### Scenario: Not connected

- **WHEN** the glasses are not connected
- **THEN** applying a profile is disabled

### Requirement: Save current settings as a profile

The user SHALL be able to save the current settings under a new name. The profile SHALL include brightness, dimmer,
colour temperature, stabilizer, UltraWide format and spatial mode as read from the glasses.

#### Scenario: Save current settings

- **WHEN** the user saves the current settings as "Movie"
- **THEN** "Movie" holds the brightness, dimmer, colour temperature, stabilizer, UltraWide format and spatial mode the
  glasses report

#### Scenario: Duplicate name

- **WHEN** the user saves a profile under a name that already exists
- **THEN** the plugin refuses with an error and keeps the existing profile
