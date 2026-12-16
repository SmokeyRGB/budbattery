# custom-tones Specification

## Purpose
Tones the user uploads for reminder rules: which files are accepted, how they are copied into the app's data folder and named, how they are listed, and how a missing file is shown.

## Requirements

### Requirement: Upload a tone
The rule editor's "Upload…" button SHALL open a file picker for WAV, OGG, FLAC and MP3 files. An accepted file SHALL become the editor's selected tone; it SHALL be used by the rule only once the rule is saved.

#### Scenario: Upload and save
- **WHEN** the user uploads a valid `doorbell.wav` in the editor of the 15% rule and saves
- **THEN** the 15% rule names the uploaded tone, and its row shows "doorbell"

#### Scenario: Upload and cancel
- **WHEN** the user uploads a valid `doorbell.wav` in the editor and cancels the editor
- **THEN** the rule keeps its old tone, and "doorbell" is still offered in the tone list

### Requirement: Upload limits
A file SHALL be accepted only when its extension is `.wav`, `.ogg`, `.flac` or `.mp3` (any case), its size is at most 5 MB (5,242,880 bytes), the app can play it, and it lasts at most 5 s. A file that the app cannot open within 5 s SHALL count as not playable.

#### Scenario: Short WAV
- **WHEN** the user uploads a 2 s WAV file of 300 KB
- **THEN** it is accepted

#### Scenario: Exactly the limits
- **WHEN** the user uploads a file of exactly 5,242,880 bytes that lasts exactly 5.0 s
- **THEN** it is accepted

### Requirement: Rejected uploads say why
A rejected upload SHALL change nothing, copy nothing and keep the editor open. The editor SHALL show a title and a message naming the file and, for size and length, the measured value rounded up to one decimal, so it is always above the limit. The message SHALL stay, with no way to dismiss it, until the next upload or until the editor closes.

#### Scenario: Too long
- **WHEN** the user uploads `alert-loop.mp3`, which lasts 8.2 s
- **THEN** the editor shows "Audio too long" and "alert-loop.mp3 is 8.2 s. Uploaded tones must be 5 s or shorter.", and the selected tone is unchanged

#### Scenario: Just over the length
- **WHEN** the user uploads a file that lasts 5,001 ms
- **THEN** it is rejected and the message says "5.1 s"

#### Scenario: Too large
- **WHEN** the user uploads `studio-chime.wav` of 6.4 MB
- **THEN** the editor shows "File too large" and "studio-chime.wav is 6.4 MB. Uploaded tones must be 5 MB or smaller."

#### Scenario: Damaged file
- **WHEN** the user uploads `broken-tone.ogg` whose content is not audio
- **THEN** the editor shows "File is not playable" and "broken-tone.ogg could not be decoded. Check that it is a valid audio file."

#### Scenario: Unsupported type
- **WHEN** the user picks `ringtone.aac` with the picker's "All files" filter
- **THEN** the editor shows "Unsupported file type" and "ringtone.aac cannot be used. Choose a WAV, OGG, FLAC, or MP3 file."

#### Scenario: No dismiss
- **WHEN** a rejection message is shown
- **THEN** it has no close button and stays until the user uploads again or closes the editor

### Requirement: Copy into app data
An accepted file SHALL be copied into the `tones` folder next to the configuration file (`%APPDATA%\budbattery\tones\`), creating the folder when needed. The original file SHALL NOT be changed. The rule SHALL keep working when the original is moved or deleted. While the copy and the check run, the editor SHALL show "Copying %1…" with the file name and no percentage, and Save SHALL be disabled.

#### Scenario: Original deleted
- **WHEN** the 15% rule uses an uploaded tone and the user deletes the original file from their Downloads folder
- **THEN** the 15% rule still plays the uploaded tone

#### Scenario: Copy fails
- **WHEN** the tones folder cannot be written while uploading `custom-bell.flac`
- **THEN** the editor shows "Could not save tone" and "Failed to copy custom-bell.flac into the budbattery tones folder. Check permissions or free space.", and the selected tone is unchanged

#### Scenario: Copying
- **WHEN** the copy of `chime-soft.ogg` is running
- **THEN** the editor shows "Copying chime-soft.ogg…" and Save is disabled

### Requirement: Uploaded tone names
A copied file SHALL keep the original file name, with each character that Windows file names or tone ids do not allow replaced by `_` and a `..` sequence replaced by `_`. When a different file of that name already exists in the folder, a number SHALL be added (`doorbell (2).wav`). When a file with the same content and name already exists, it SHALL be reused and no copy made. The display name SHALL be the file name without its extension.

#### Scenario: Same name, different sound
- **WHEN** `doorbell.wav` was uploaded and the user uploads another file also named `doorbell.wav` with a different sound
- **THEN** it is stored as `doorbell (2).wav` and offered as "doorbell (2)"

#### Scenario: Same file twice
- **WHEN** the user uploads the same `doorbell.wav` twice
- **THEN** the folder holds one `doorbell.wav` and the tone list lists "doorbell" once

### Requirement: Uploaded tones are offered to every rule
The tone list SHALL offer every file with a supported extension in the tones folder, for every rule of every device, read each time the tone list is shown.

#### Scenario: Tone uploaded in another rule
- **WHEN** the user uploaded `doorbell.wav` while editing the 40% rule and then edits the 15% rule
- **THEN** the 15% rule's list offers "doorbell"

### Requirement: Missing uploaded tone
A rule that names an uploaded tone whose file is gone SHALL keep naming it. Its row and the editor SHALL show the tone's name marked as missing, and the reminder SHALL play the default tone, as the reminder-handlers capability defines.

#### Scenario: File deleted from app data
- **WHEN** the 15% rule names "doorbell" and `doorbell.wav` was deleted from the tones folder
- **THEN** the row shows "doorbell (missing)" and the rule still names "doorbell"

### Requirement: Delete an uploaded tone
Each uploaded tone in the tone list SHALL have a delete button that deletes its file from the tones folder at once, without a confirmation, and removes it from the list. Shipped tones SHALL have no delete button. Rules that name the deleted tone SHALL keep naming it and show it as missing. When the deleted tone was selected in the editor, the editor SHALL select the default tone. A tone that is playing SHALL be stopped first.

#### Scenario: Delete an unused tone
- **WHEN** the user deletes "doorbell" in the tone list and no rule uses it
- **THEN** `doorbell.wav` is gone from the tones folder and "doorbell" is no longer listed

#### Scenario: Delete a tone a rule uses
- **WHEN** the 15% rule uses "doorbell" and the user deletes "doorbell" while editing the 40% rule
- **THEN** the 15% rule's row shows "doorbell (missing)" and its reminder plays the default tone

#### Scenario: Delete the selected tone
- **WHEN** "doorbell" is selected in the editor and the user deletes it
- **THEN** the editor selects Chime (default)

#### Scenario: Delete while previewing
- **WHEN** "doorbell" is playing as a preview and the user deletes it
- **THEN** the preview stops and the file is deleted

### Requirement: Failed delete says why
When the file cannot be deleted, the tone SHALL stay listed, and the editor SHALL show the title "Could not delete tone" and "%1 could not be deleted. Close any program that uses it and try again." in the rejection box, until the next upload or delete or until the editor closes.

#### Scenario: File locked
- **WHEN** another program holds `doorbell.wav` open and the user deletes "doorbell"
- **THEN** "doorbell" is still listed and the editor says it could not be deleted
