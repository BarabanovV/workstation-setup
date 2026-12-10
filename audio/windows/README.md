# Windows audio handoff

## About

This directory is reserved for Windows. No Windows audio installer or verified Windows release is included yet. Add Windows scripts and tests here. Keep the existing desktop and PhoneBox components independent.

Read the [shared EQ format](../README.md#profile-format) and load files from `../profiles/` relative to the script directory. A PowerShell script can use `Join-Path $PSScriptRoot '../profiles'`. Generate platform-specific presets locally. Keep endpoint IDs, account paths, recordings, backups and complete PhoneBox exports out of Git.

## Install

There is nothing to install yet. A future installer should save the existing audio configuration, map endpoints locally and support removing only its own changes. Document dependencies, tested Windows versions and the actual live microphone chain.

## Check

From the repository root in PowerShell, inspect the profiles without changing audio settings.

```powershell
Get-ChildItem ./audio/profiles/*.json | ForEach-Object {
    $profile = Get-Content -Raw $_.FullName | ConvertFrom-Json
    [pscustomobject]@{ Profile = $profile.id; Bands = $profile.filters.Count; Preamp = $profile.preamp_db }
}
```

Expect 10 headphone, 3 speaker and 6 microphone filters. Verify Flat, separate volumes, monitor reconnect and microphone mute on Windows. The existing PhoneBox convention uses shortcut `output-toggle`, push key `windows-output` and states `headphones`, `speakers`, `other`, `unavailable`. Keep the Ubuntu push key separate.

## Uninstall

This handoff makes no system changes. Preserve any existing Windows setup until its replacement and rollback have been tested.
