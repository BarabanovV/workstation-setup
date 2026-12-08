#Requires AutoHotkey v2.0
#SingleInstance Ignore
#NoTrayIcon

SetWorkingDir A_ScriptDir
config := A_ScriptDir "\Desktop-Session.ini"
started := A_TickCount
failed := false
micChecked := false
logDir := EnvGet("LOCALAPPDATA") "\WorkstationSetup"
DirCreate logDir
logPath := logDir "\last-start.log"
try FileDelete(logPath)
Record(FormatTime(, "yyyy-MM-dd HH:mm:ss"))

try {
    if !FileExist(config)
        throw Error("Missing Desktop-Session.ini")
    layout := Flag("Layout")
    atlas := Flag("WallpaperAtlas")
    agent := Setting("PhoneBox", "Agent")
    recoverUsb := Flag("RecoverMiA3Usb", "PhoneBox")
    stopAgent := Flag("StopAgentAtSignOut", "PhoneBox")
    if (recoverUsb || stopAgent) && !agent
        throw Error("Set PhoneBox / Agent before enabling session helpers")
    if recoverUsb && !FileExist("Check-PhoneBox-Usb.ps1")
        throw Error("Missing Check-PhoneBox-Usb.ps1")
    if stopAgent {
        if !FileExist("PhoneBox-Session.ahk")
            throw Error("Missing PhoneBox-Session.ahk")
        agentPath := agent
        if RegExMatch(agent, "i)\.lnk$")
            FileGetShortcut(agent, &agentPath)
        if !FileExist(agentPath) || !RegExMatch(agentPath, "i)\\PhoneBoxAgent\.exe$")
            throw Error("Agent must point directly to PhoneBoxAgent.exe or its shortcut")
    }
    mouse := Setting("PhoneBox", "Mouse")
    mic := Setting("PhoneBox", "Microphone")
    python := Setting("PhoneBox", "Python")
    if mic && !python && mouse
        FileGetShortcut(mouse, &python)
    if mic && !python
        throw Error("Microphone needs Python or an Android Mouse shortcut")
    shortcuts := Map()
    for line in StrSplit(IniRead(config, "Shortcuts",, ""), "`n", "`r") {
        if line = ""
            continue
        label := Trim(StrSplit(line, "=", , 2)[1])
        path := Setting("Shortcuts", label)
        if path
            shortcuts[label] := path
    }
    restore := '"' A_AhkPath '" "' A_ScriptDir '\Restore-Desktop-Apps.ahk"'
    if layout && !FileExist(A_ScriptDir "\Restore-Desktop-Apps.ahk")
        throw Error("Missing Restore-Desktop-Apps.ahk")
    if layout && RunWait(restore " --check", A_ScriptDir, "Hide")
        throw Error("Check Desktop-Layout.ini and Restore-Desktop-Apps.ahk")
} catch Error as err {
    Record("Configuration error: " err.Message)
    ExitApp 2
}
if A_Args.Length && A_Args[1] = "--check" {
    Record("Configuration OK")
    ExitApp 0
}

if agent && !ProcessExist("PhoneBoxAgent.exe")
    Launch("PhoneBox", agent)
if stopAgent {
    handler := '"' A_AhkPath '" "' A_ScriptDir '\PhoneBox-Session.ahk" "' agent '" "' agentPath '"'
    if mic
        handler .= ' "' python '" "' mic '"'
    Launch("PhoneBox session handler", handler)
}
if recoverUsb
    Launch("PhoneBox USB check", 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' A_ScriptDir '\Check-PhoneBox-Usb.ps1"', "Hide")

; Explorer must exist before registering tray icons.
while !DllCall("FindWindowW", "str", "Shell_TrayWnd", "ptr", 0, "ptr") && A_TickCount - started < 15000
    Sleep 100

if mouse && !Running("PhoneBoxAndroidMouse")
    Launch("Android Mouse", mouse)
if atlas {
    command := RegRead("HKCU\Software\Microsoft\Windows\CurrentVersion\Run", "Wallpaper Atlas", "")
    approval := RegRead("HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", "Wallpaper Atlas", "")
    if command && (approval = "" || SubStr(approval, 1, 2) = "02" || SubStr(approval, 1, 2) = "06")
        Launch("Wallpaper Atlas", command)
    else
        Record("Wallpaper Atlas skipped (startup disabled or missing)")
}
for label, path in shortcuts
    Launch(label, path)

; Run the mic readiness check independently during layout restoration.
if mic && !Running("PhoneBoxDefaultInputStatus")
    SetTimer StartMicrophone, -1
if layout {
    Record("Starting desktop layout")
    try {
        result := RunWait(restore " --login", A_ScriptDir, "Hide")
        Record("Desktop layout exited " result)
        if result
            failed := true
    } catch Error as err {
        failed := true
        Record("Desktop layout failed: " err.Message)
    }
}
if mic && !Running("PhoneBoxDefaultInputStatus") && !micChecked
    StartMicrophone()
ExitApp failed ? 1 : 0

Flag(key, section := "Session") {
    value := section = "Session" ? IniRead(config, section, key) : IniRead(config, section, key, "0")
    if !RegExMatch(value, "^[01]$")
        throw Error("Use 0 or 1 for " key)
    return Integer(value)
}

Setting(section, key) {
    path := IniRead(config, section, key, "")
    if !path
        return ""
    size := DllCall("ExpandEnvironmentStringsW", "str", path, "ptr", 0, "uint", 0)
    expanded := Buffer(size * 2)
    DllCall("ExpandEnvironmentStringsW", "str", path, "ptr", expanded, "uint", size)
    path := StrGet(expanded)
    if !FileExist(path) || InStr(FileExist(path), "D")
        throw Error("Missing file for " section " / " key)
    return path
}

Launch(label, command, options := "") {
    global failed
    try {
        Run(command, A_ScriptDir, options)
        Record(label " launched")
    } catch Error as err {
        failed := true
        Record(label " failed: " err.Message)
    }
}

Running(name) {
    handle := DllCall("OpenMutexW", "uint", 0x100000, "int", 0, "str", "Local\" name, "ptr")
    if !handle
        return false
    DllCall("CloseHandle", "ptr", handle)
    return true
}

StartMicrophone() {
    global failed, micChecked
    SetTimer StartMicrophone, 0
    micChecked := true
    deadline := A_TickCount + 60000
    while !Running("PhoneBoxDefaultInputStatus") {
        try {
            request := ComObject("WinHttp.WinHttpRequest.5.1")
            request.SetProxy(1)
            request.SetTimeouts(250, 250, 250, 500)
            request.Open("HEAD", "http://127.0.0.1:8765/", false)
            request.Send()
            if request.Status > 0 {
                Launch("Mic status", '"' python '" "' mic '" panel-status')
                return
            }
        }
        if A_TickCount >= deadline {
            failed := true
            Record("PhoneBox did not respond within 60 seconds")
            return
        }
        Sleep 250
    }
}

Record(message) {
    try FileAppend((A_TickCount - started) " ms  " message "`n", logPath, "UTF-8")
}
