#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon

DetectHiddenWindows true
SetWinDelay -1
DllCall("SetThreadDpiAwarenessContext", "ptr", -4, "ptr")

try {
    apps := ReadLayout(A_ScriptDir "\Desktop-Layout.ini")
} catch Error as err {
    OutputDebug "Desktop layout: " err.Message
    ExitApp 2
}
if A_Args.Length && A_Args[1] = "--check"
    ExitApp 0
if A_Args.Length && A_Args[1] = "--login" && FileExist(A_ScriptDir "\Ubuntu-Desktops.ahk")
    Run('"' A_AhkPath '" "' A_ScriptDir '\Ubuntu-Desktops.ahk"')

desktopKey := "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops"
started := A_TickCount
created := 0
stable := 0
lastCount := 0
while A_TickCount - started < 120000 {
    Sleep 150
    if !DllCall("FindWindowW", "str", "Shell_TrayWnd", "ptr", 0, "ptr")
        continue
    for app in apps {
        if app.id && !app.HasOwnProp("launched") && !ProcessExist(app.exe) {
            try {
                Run("explorer.exe shell:AppsFolder\" app.id)
                app.launched := true
            }
        }
    }
    try {
        ids := RegRead(desktopKey, "VirtualDesktopIDs")
        count := StrLen(ids) // 32
        ready := true
        if count < apps.required {
            ; Let Explorer restore existing desktops before adding missing ones.
            if A_TickCount - started > 5000 && count > lastCount && created < apps.required - 1 {
                CreateDesktop()
                lastCount := count
                created += 1
            }
        }
        for app in apps {
            try {
                target := SubStr(ids, (app.desktop - 1) * 32 + 1, 32)
                hwnd := MainWindow(app)
                if hwnd && StrLen(target) = 32 && PlaceWindow(hwnd, target) && FitWindow(hwnd, app.bounds)
                    continue
            }
            ready := false
        }
        stable := ready ? stable + 1 : 0
        if stable >= 5
            ExitApp 0
    } catch {
        stable := 0
    }
}
ExitApp 1

ReadLayout(path) {
    entries := []
    entries.required := 1
    for exe in StrSplit(IniRead(path), "`n", "`r") {
        if !RegExMatch(exe, "i)^[^\\/:*?<>|]+\x2eexe$")
            throw Error("Expected an executable name: " exe)
        desktop := IniRead(path, exe, "Desktop")
        bounds := StrSplit(IniRead(path, exe, "Bounds"), ",", " ")
        if !IsInteger(desktop) || desktop < 1 || desktop > 32 || bounds.Length != 4
            throw Error("Invalid desktop or bounds for " exe)
        for value in bounds {
            if !IsInteger(value) || value < 0 || value > 100
                throw Error("Invalid percentage for " exe)
        }
        if Integer(bounds[1]) >= Integer(bounds[3]) || Integer(bounds[2]) >= Integer(bounds[4])
            throw Error("Empty rectangle for " exe)
        pattern := IniRead(path, exe, "ClassPattern", "")
        RegExMatch("", pattern)
        id := IniRead(path, exe, "AppID", "")
        if id && !RegExMatch(id, "^[\w.-]+![\w.-]+$")
            throw Error("Invalid Store AppID for " exe)
        entries.Push({exe: exe, desktop: desktop, bounds: bounds, pattern: pattern, id: id})
        entries.required := Max(entries.required, desktop)
    }
    return entries
}

FitWindow(hwnd, bounds) {
    ; Exclude invisible resize borders and round shared edges consistently.
    MonitorGetWorkArea(MonitorGetPrimary(), &left, &top, &endX, &endY)
    x := left + Round((endX - left) * bounds[1] / 100)
    y := top + Round((endY - top) * bounds[2] / 100)
    width := left + Round((endX - left) * bounds[3] / 100) - x
    height := top + Round((endY - top) * bounds[4] / 100) - y
    if WinGetMinMax(hwnd) {
        DllCall("ShowWindow", "ptr", hwnd, "int", 4) ; SW_SHOWNOACTIVATE
        return false
    }
    WinGetPos &wx, &wy, &ww, &wh, hwnd
    frame := Buffer(16)
    if DllCall("dwmapi\DwmGetWindowAttribute", "ptr", hwnd, "uint", 9, "ptr", frame, "uint", 16)
        return false
    fx := NumGet(frame, 0, "int"), fy := NumGet(frame, 4, "int")
    fw := NumGet(frame, 8, "int") - fx, fh := NumGet(frame, 12, "int") - fy
    if fx = x && fy = y && fw = width && fh = height
        return true
    DllCall("SetWindowPos", "ptr", hwnd, "ptr", 0, "int", x + wx - fx, "int", y + wy - fy,
        "int", width + ww - fw, "int", height + wh - fh, "uint", 0x14) ; preserve focus and Z order
    return false
}

MainWindow(app) {
    for hwnd in WinGetList("ahk_exe " app.exe) {
        if DllCall("GetWindow", "ptr", hwnd, "uint", 4, "ptr") || (WinGetExStyle(hwnd) & 0x80)
            continue
        if app.pattern ? RegExMatch(WinGetClass(hwnd), app.pattern) : DllCall("IsWindowVisible", "ptr", hwnd)
            return hwnd
    }
    return 0
}

DesktopManager(shell) {
    ; The private interface below is specific to the tested Explorer ABI.
    if VerCompare(A_OSVersion, "10.0.26300") != 0
        throw Error("Unsupported Windows build")
    return ComObjQuery(shell, "{C5E0CDCA-7B6E-41B2-9FC4-D93975CC467B}", "{53F5CA0B-158F-4124-900C-057158060B27}")
}

ExplorerShell() {
    return ComObject("{C2F03A33-21F5-47FA-B4BB-156362A2F239}", "{6D5140C1-7436-11CE-8034-00AA006009FA}")
}

CreateDesktop() {
    manager := DesktopManager(ExplorerShell())
    ComCall(11, manager, "ptr*", &ptr := 0)
    if ptr
        ObjRelease(ptr)
}

PlaceWindow(hwnd, hex) {
    publicManager := ComObject("{AA509086-5CA9-4C25-8F95-589D3C07B48A}", "{A5CD92FF-29BE-454C-8D04-D82879FB3F1B}")
    current := Buffer(16)
    ComCall(4, publicManager, "ptr", hwnd, "ptr", current)
    guid := Buffer(16)
    loop 16
        NumPut("UChar", Integer("0x" SubStr(hex, 2 * A_Index - 1, 2)), guid, A_Index - 1)
    if DllCall("msvcrt\memcmp", "ptr", current, "ptr", guid, "uptr", 16, "int") = 0
        return true

    shell := ExplorerShell()
    manager := DesktopManager(shell)
    ComCall(14, manager, "ptr", guid, "ptr*", &desktopPtr := 0)
    desktop := ComValue(13, desktopPtr, 1)
    iid := "{1841C6D7-4F9D-42C0-AF41-8747538F10E5}"
    views := ComObjQuery(shell, iid, iid)
    ComCall(6, views, "ptr", hwnd, "ptr*", &viewPtr := 0)
    view := ComValue(13, viewPtr, 1)
    ComCall(4, manager, "ptr", ComObjValue(view), "ptr", ComObjValue(desktop))
    return false
}
