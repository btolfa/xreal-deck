# Spec Delta

## MODIFIED Requirements

### Requirement: Partial profiles

A profile SHALL hold a value only for the settings it names: any of brightness, dimmer, colour temperature,
stabilizer, spatial mode, UltraWide. A profile SHALL NOT hold an UltraWide format together with a spatial mode other
than Anchor. Applying it SHALL leave every other setting unchanged. Profiles saved before colour temperature and
UltraWide existed SHALL keep working unchanged.

#### Scenario: Native leaves brightness alone

- **GIVEN** the user set brightness to 7
- **WHEN** the user applies "Native"
- **THEN** only spatial mode is sent and brightness stays 7

#### Scenario: UltraWide with Follow

- **WHEN** `profiles.json` holds a profile with UltraWide 32:9 and spatial mode Follow
- **THEN** the plugin refuses the file as an unexpected format, like any other invalid profile

#### Scenario: Older profile without the new settings

- **GIVEN** a profile saved with only brightness, dimmer, spatial mode and stabilizer
- **WHEN** the user applies it
- **THEN** those four settings are sent and colour temperature and UltraWide stay as they were

### Requirement: Apply a profile

Applying a profile SHALL set its values on the glasses in the order dimmer, brightness, colour temperature,
stabilizer, spatial mode, UltraWide, and SHALL stop at the first setting the glasses reject or do not answer,
reporting which settings were applied and which failed.

#### Scenario: All settings accepted

- **WHEN** the user applies "XRGaming" and the glasses accept every setting
- **THEN** the panel shows spatial mode Follow, stabilizer off, and "XRGaming" as the last applied profile

#### Scenario: A setting is rejected

- **WHEN** the glasses reject the stabilizer setting while "XRGaming" is applied
- **THEN** the plugin does not send spatial mode, and the panel names stabilizer as failed with the glasses' status

#### Scenario: UltraWide profile opens in its format

- **GIVEN** a profile with UltraWide 32:9 and spatial mode Anchor
- **WHEN** the user applies it
- **THEN** UltraWide is sent after spatial mode and the virtual screen shows 32:9

#### Scenario: Not connected

- **WHEN** the glasses are not connected
- **THEN** applying a profile is disabled

### Requirement: Save current settings as a profile

The user SHALL be able to save the current settings under a new name, or over the selected user profile when no name
is entered. The profile SHALL include brightness, dimmer,
colour temperature, stabilizer, spatial mode and UltraWide (off or the format) as read from the glasses. Built-in
profiles SHALL NOT be overwritten.

#### Scenario: Save current settings

- **WHEN** the user saves the current settings as "Movie"
- **THEN** "Movie" holds the brightness, dimmer, colour temperature, stabilizer, spatial mode and UltraWide the
  glasses report

#### Scenario: Duplicate name

- **WHEN** the user saves a profile under a name that already exists
- **THEN** the plugin refuses with an error and keeps the existing profile

#### Scenario: Overwrite the selected profile

- **GIVEN** the user selected "Movie" and changed brightness
- **WHEN** the user saves with the name field empty
- **THEN** "Movie" holds the current settings and stays selected

#### Scenario: Built-in selected, no name

- **WHEN** a built-in profile is selected and the name field is empty
- **THEN** saving is disabled
