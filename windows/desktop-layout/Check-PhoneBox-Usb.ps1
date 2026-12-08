$ErrorActionPreference = 'Stop'
$log = Join-Path $env:LOCALAPPDATA 'WorkstationSetup\phonebox-usb.log'
Add-Type -TypeDefinition @'
public static class PhoneBoxSession {
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    public static extern int GetSystemMetrics(int index);
}
'@

function Test-SessionActive {
    return [PhoneBoxSession]::GetSystemMetrics(0x2000) -eq 0 -and
        $null -ne (Get-Process PhoneBoxAgent -ErrorAction SilentlyContinue)
}

function Write-Status([string]$message) {
    Set-Content -LiteralPath $log -Value "$(Get-Date -Format s) $message" -Encoding UTF8
}

function Get-AdbState {
    if (!(Test-SessionActive)) { return 'stopping' }
    $lines = @(& $adb devices)
    if ($LASTEXITCODE -ne 0 -or $lines[0] -ne 'List of devices attached') {
        return 'error'
    }
    $devices = @($lines | Select-Object -Skip 1 | Where-Object { $_.Trim() })
    if (!$devices.Count) { return 'empty' }
    if ($devices -match "^$serial\s+device\s*$") { return 'connected' }
    return 'busy'
}

try {
    $adb = (Get-Command adb.exe -CommandType Application | Select-Object -First 1).Source
    # Allow PhoneBox and Windows USB enumeration to finish first.
    for ($i = 0; $i -lt 12; $i++) {
        if (Get-Process PhoneBoxAgent -ErrorAction SilentlyContinue) {
            $phone = Get-PnpDevice -PresentOnly -Class USBDevice -ErrorAction SilentlyContinue |
                Where-Object { $_.InstanceId -like 'USB\VID_2717&PID_FF08\*' -and $_.FriendlyName -eq 'Mi A3' -and $_.Status -eq 'OK' } |
                Select-Object -First 1
            if ($phone) { break }
        }
        Start-Sleep -Seconds 4
    }
    if (!$phone) {
        Write-Status 'PhoneBox or Mi A3 unavailable'
        return
    }
    $serial = [regex]::Escape(($phone.InstanceId -split '\\')[-1])
    for ($i = 0; $i -lt 3; $i++) {
        $state = Get-AdbState
        if ($state -ne 'empty') {
            Write-Status "ADB $state"
            return
        }
        if ($i -lt 2) { Start-Sleep -Seconds 6 }
    }
    if (!(Get-PnpDevice -PresentOnly -InstanceId $phone.InstanceId -ErrorAction SilentlyContinue)) { return }
    if ((Get-AdbState) -ne 'empty') { return }
    & $adb kill-server
    if ($LASTEXITCODE -ne 0) { throw 'ADB stop failed' }
    if (!(Test-SessionActive)) { return }
    & $adb start-server
    Start-Sleep -Seconds 4
    Write-Status "After one ADB restart: $(Get-AdbState)"
} catch {
    Write-Status "Check failed: $_"
    exit 1
}
