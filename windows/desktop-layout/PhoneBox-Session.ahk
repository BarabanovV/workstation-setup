#Requires AutoHotkey v2.0
#SingleInstance Ignore
#NoTrayIcon
Persistent

if A_Args.Length != 2 && A_Args.Length != 4
    ExitApp 2
SetWorkingDir A_ScriptDir
logDir := EnvGet("LOCALAPPDATA") "\WorkstationSetup"
agent := A_Args[1]
agentPath := A_Args[2]
stopped := false
; Run before normal applications (0x280) while Windows still accepts replies.
DllCall("SetProcessShutdownParameters", "uint", 0x3FF, "uint", 0)
OnMessage(0x11, QueryEndSession)
OnMessage(0x16, EndSession)

QueryEndSession(wParam, lParam, msg, hwnd) {
    global stopped
    ; Ignore Restart Manager requests to close apps for servicing.
    if (lParam & 1) || stopped
        return 1
    try {
        pid := ProcessExist("PhoneBoxAgent.exe")
        if pid && ProcessGetPath(pid) = agentPath {
            ; Closing the tray window alone leaves the ADB poller running.
            stopped := !!ProcessClose(pid)
            if stopped
                Record("Stopped PhoneBoxAgent before session end")
        }
    } catch Error as err {
        Record(err.Message)
    }
    return 1
}

EndSession(ending, *) {
    if !ending && stopped
        SetTimer ResumePanel, -500
}

ResumePanel() {
    global stopped
    if DllCall("GetSystemMetrics", "int", 0x2000) {
        SetTimer ResumePanel, -500
        return
    }
    try {
        if !ProcessExist("PhoneBoxAgent.exe")
            Run(agent,, "Hide")
        stopped := false
        Record("Shutdown canceled, restored PhoneBox")
        if A_Args.Length = 4
            SetTimer ResumeMic, -4500
    } catch Error as err {
        Record(err.Message)
    }
}

ResumeMic() {
    handle := DllCall("OpenMutexW", "uint", 0x100000, "int", 0, "str", "Local\PhoneBoxDefaultInputStatus", "ptr")
    if handle {
        DllCall("CloseHandle", "ptr", handle)
        return
    }
    try {
        Run('"' A_Args[3] '" "' A_Args[4] '" panel-status',, "Hide")
    }
}

Record(message) {
    try FileAppend(FormatTime(, "yyyy-MM-dd HH:mm:ss") " " message "`n", logDir "\phonebox-session.log", "UTF-8")
}
