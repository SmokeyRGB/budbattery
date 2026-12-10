# device-change-events Specification

## Purpose
Tells the app when Windows reports a Bluetooth device connecting or disconnecting, or the Bluetooth radio turning on or off, so the app can read fresh battery state at once instead of waiting for the next scheduled poll.

## Requirements

### Requirement: Report Bluetooth connection changes
While the app runs, the watcher SHALL report each time Windows signals that any known Bluetooth device connected or disconnected, whether or not that device is tracked. A report carries no battery value and no device state; the app reads both from the backend as before.

#### Scenario: Tracked headset connects
- **WHEN** the tracked headset connects while the app runs
- **THEN** the watcher reports a change within 1 second of Windows signalling it

#### Scenario: Untracked device disconnects
- **WHEN** a Bluetooth device that is not tracked disconnects
- **THEN** the watcher reports a change

### Requirement: Report the Bluetooth radio turning on or off
The watcher SHALL report Bluetooth being turned off or on in Windows the same way as a connection change, also when no Bluetooth device is connected (verified in change 04b's spike, ADR 0022).

#### Scenario: Bluetooth turned off with nothing connected
- **WHEN** no Bluetooth device is connected and the owner turns Bluetooth off in Windows Settings
- **THEN** the watcher reports a change

#### Scenario: Bluetooth turned on again
- **WHEN** the owner turns Bluetooth on again
- **THEN** the watcher reports a change

### Requirement: Recover when the Bluetooth radio returns
When the Bluetooth radio is removed while the app runs (adapter disabled, driver restarted, USB adapter unplugged) and later returns, the watcher SHALL report connection changes again without a restart of the app. The same SHALL hold when no radio is present at start and one appears later.

#### Scenario: Adapter disabled and enabled in Device Manager
- **WHEN** the owner disables the Bluetooth adapter in Device Manager, enables it again, and then connects the headset
- **THEN** the watcher reports the connect within 1 second of Windows signalling it

#### Scenario: No radio at start
- **WHEN** the app starts while no Bluetooth radio is present, and a radio appears later
- **THEN** connection changes after its arrival are reported

### Requirement: Never block removal of the radio
The watcher SHALL release everything it holds on the Bluetooth radio when Windows asks to remove the radio, so the app never prevents or delays disabling or removing the adapter.

#### Scenario: Disable the adapter while the app runs
- **WHEN** the owner disables the Bluetooth adapter in Device Manager while the app runs
- **THEN** the adapter is disabled without Windows asking for a restart or naming the app as a blocker

### Requirement: Ignore unrelated devices
Notifications about devices that are not Bluetooth devices (USB sticks, monitors, audio endpoints of non-Bluetooth hardware) SHALL NOT be reported.

#### Scenario: USB stick plugged in
- **WHEN** a USB storage device is plugged in while the app runs
- **THEN** the watcher reports nothing

### Requirement: Reports never block Windows or the UI
The watcher SHALL return from every Windows notification callback without waiting on a scan, a save, a lock held by a poll, or the UI thread. It SHALL hand each report to the UI thread as a queued notification.

#### Scenario: Notification during a slow scan
- **WHEN** a connect is signalled while a scan takes 5 seconds
- **THEN** the callback returns at once, and the report reaches the UI thread without waiting for the scan

### Requirement: Subscription failure does not stop the app
If one of the watcher's subscriptions fails at start, the watcher SHALL log one warning naming it and its reason, and keep the subscriptions that worked. If all fail, it SHALL report nothing and the app SHALL keep running on scheduled polls alone. A failed subscription is not retried during the same run; re-opening the radio (requirement "Recover when the Bluetooth radio returns") is not a retry.

#### Scenario: Subscription refused
- **WHEN** Windows rejects every subscription at start
- **THEN** the log holds one warning per subscription, the tray icon appears, and polls continue every 30 seconds

#### Scenario: One subscription refused
- **WHEN** Windows rejects only the subscription for Bluetooth on/off
- **THEN** the log holds one warning for it, and headset connects and disconnects are still reported

### Requirement: Unsubscribe on quit
On quit the watcher SHALL remove all its subscriptions and release the radio before the process exits. After that it SHALL report nothing, and no Windows callback SHALL run code of the app.

#### Scenario: Device connects during quit
- **WHEN** a device connects after the user chose Quit and the subscription was removed
- **THEN** no report is delivered and the process exits with code 0
