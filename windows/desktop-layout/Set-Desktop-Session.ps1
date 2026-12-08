[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$AutoHotkey,
    [switch]$Remove
)

$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$name = "Workstation Setup - Desktop Session - $($identity.User.Value)"
$launcher = Join-Path $PSScriptRoot 'Start-Desktop-Session.ahk'
$arguments = '"' + $launcher + '"'
$existing = Get-ScheduledTask -TaskPath '\' | Where-Object TaskName -eq $name
if ($existing -and ($existing.Actions.Count -ne 1 -or $existing.Actions[0].Arguments -ne $arguments)) {
    throw "A task with this name belongs to another installation. Use its original folder to remove it."
}

if ($Remove) {
    if ($existing -and $PSCmdlet.ShouldProcess($name, 'Remove sign-in task')) {
        Unregister-ScheduledTask -TaskName $name -TaskPath '\' -Confirm:$false
    }
    return
}

if (!$AutoHotkey) {
    $AutoHotkey = @(
        "$env:LOCALAPPDATA\Programs\AutoHotkey\v2\AutoHotkey64.exe"
        "$env:ProgramFiles\AutoHotkey\v2\AutoHotkey64.exe"
    ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
}
if (!$AutoHotkey) {
    throw 'Install AutoHotkey v2 or supply -AutoHotkey with its full executable path.'
}
$exe = (Get-Item -LiteralPath $AutoHotkey).FullName
if (!(Test-Path -LiteralPath $launcher -PathType Leaf)) { throw "Missing $launcher" }
if (!$PSCmdlet.ShouldProcess($name, 'Validate settings and register sign-in task')) { return }

$check = Start-Process -FilePath $exe -ArgumentList ('/ErrorStdOut ' + $arguments + ' --check') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -Wait
if ($check.ExitCode -ne 0) {
    throw "Configuration check failed. See $env:LOCALAPPDATA\WorkstationSetup\last-start.log"
}

$action = New-ScheduledTaskAction -Execute $exe -Argument $arguments -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
$principal = New-ScheduledTaskPrincipal -UserId $identity.Name -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 4) -MultipleInstances IgnoreNew
$task = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -Settings $settings
Register-ScheduledTask -TaskPath '\' -TaskName $name -InputObject $task -Force | Select-Object TaskName, State
