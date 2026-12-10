[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SoundVolumeView,
    [switch]$Remove,
    [switch]$Preview
)
$ErrorActionPreference = 'Stop'
$exe = Get-Item -LiteralPath $SoundVolumeView
if ($exe.Name -ne 'SoundVolumeView.exe' -or $exe.PSIsContainer) { throw 'Expected SoundVolumeView.exe' }
$dir = Join-Path $env:LOCALAPPDATA 'WorkstationAudio'
$map = Get-Content -Raw -LiteralPath (Join-Path $dir 'devices.json') | ConvertFrom-Json
$a = ([guid]$map.headphones).ToString('B')
$b = ([guid]$map.speakers).ToString('B')
if ($a -eq $b) { throw 'Two distinct playback endpoints required' }
$arguments = "/SwitchDefault `"{0.0.0.00000000}.$a`" `"{0.0.0.00000000}.$b`" all"
$path = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Workstation Audio.lnk'
$marker = Join-Path $dir 'hotkey.sha256'
if ($Preview) { Write-Output $arguments; return }
if ($Remove) {
    if ((Get-FileHash -LiteralPath $path).Hash -ne (Get-Content -LiteralPath $marker) ) {
        throw 'Shortcut has changed. Inspect it before removal.'
    }
    Remove-Item -LiteralPath $path
    Remove-Item -LiteralPath $marker
    return
}
if ((Test-Path -LiteralPath $path) -or (Test-Path -LiteralPath $marker)) { throw 'Shortcut already exists' }
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
$link.TargetPath = $exe.FullName
$link.WorkingDirectory = $exe.DirectoryName
$link.Arguments = $arguments
$link.Description = 'HD 599 SE (Realtek) / SADA (monitor)'
$link.Hotkey = 'CTRL+ALT+F10'
$link.Save()
(Get-FileHash -LiteralPath $path).Hash | Set-Content -LiteralPath $marker -Encoding ascii
