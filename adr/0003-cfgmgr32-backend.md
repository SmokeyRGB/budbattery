# 0003: Read battery via ctypes + cfgmgr32, not PowerShell

Status: Accepted (2026-12-08)

## Context
The battery value lives in device property `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2`. PowerShell takes about 1 s per call and flashes a console window.

## Decision
Read the property directly with `ctypes` and `cfgmgr32.dll` (`CM_Get_Device_ID_List`, `CM_Locate_DevNode`, `CM_Get_DevNode_PropertyW`). Never shell out to PowerShell. The `wmi` package is only a fallback. Nodes are grouped by Bluetooth MAC (part of the HF device instance ID). No admin rights needed.

## Consequences
- No dependencies, millisecond reads.
- Change 01 must confirm the output matches the owner's old PowerShell script.
