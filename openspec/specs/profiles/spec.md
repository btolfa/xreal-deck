# profiles Specification

## Purpose

Lets the user switch the glasses between saved sets of settings in one tap, for example between a setup for
XRGaming's virtual screen and the glasses' native Anchor mode.

## Requirements

### Requirement: Built-in profiles

The plugin SHALL provide two profiles that cannot be deleted or edited: "XRGaming" (spatial mode Follow, stabilizer
off) and "Native" (spatial mode Anchor).

#### Scenario: Built-ins present on first run

- **WHEN** the user opens the panel for the first time
- **THEN** the profile list contains "XRGaming" and "Native"

### Requirement: Partial profiles

A profile SHALL hold a value only for the settings it names: any of brightness, dimmer, spatial mode, stabilizer.
Applying it SHALL leave every other setting unchanged.

#### Scenario: Native leaves brightness alone

- **GIVEN** the user set brightness to 7
- **WHEN** the user applies "Native"
- **THEN** only spatial mode is sent and brightness stays 7

### Requirement: Apply a profile

Applying a profile SHALL set its values on the glasses in the order dimmer, brightness, stabilizer, spatial mode, and
SHALL stop at the first setting the glasses reject or do not answer, reporting which settings were applied and which failed.

#### Scenario: All settings accepted

- **WHEN** the user applies "XRGaming" and the glasses accept every setting
- **THEN** the panel shows spatial mode Follow, stabilizer off, and "XRGaming" as the last applied profile

#### Scenario: A setting is rejected

- **WHEN** the glasses reject the stabilizer setting while "XRGaming" is applied
- **THEN** the plugin does not send spatial mode, and the panel names stabilizer as failed with the glasses' status

#### Scenario: Not connected

- **WHEN** the glasses are not connected
- **THEN** applying a profile is disabled

### Requirement: Save current settings as a profile

The user SHALL be able to save the current settings under a new name, or over the selected user profile when no name
is entered. The profile SHALL include brightness, dimmer, spatial mode and stabilizer as read from the glasses.
Built-in profiles SHALL NOT be overwritten.

#### Scenario: Save current settings

- **WHEN** the user saves the current settings as "Movie"
- **THEN** "Movie" holds the brightness, dimmer, spatial mode and stabilizer the glasses report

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

### Requirement: Delete a user profile

The user SHALL be able to delete profiles they saved; built-in profiles SHALL NOT offer deletion.

#### Scenario: Delete saved profile

- **WHEN** the user deletes "Movie"
- **THEN** "Movie" is gone from the list, also after a restart

### Requirement: Profiles persist

User profiles SHALL survive plugin reloads, Steam restarts and Deck reboots, and SHALL be removed when the plugin is uninstalled.

#### Scenario: Survive reboot

- **GIVEN** the user saved "Movie"
- **WHEN** the Deck reboots and the user opens the panel
- **THEN** "Movie" is in the list with the same values
