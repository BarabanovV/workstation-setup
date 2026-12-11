#Requires AutoHotkey v2.0
#SingleInstance Off
#NoTrayIcon

if A_Args.Length = 1 && A_Args[1] = "display-toggle" {
    guard := DllCall("CreateMutex", "Ptr", 0, "Int", true, "Str", "Local\PhoneBoxDisplayToggle", "Ptr")
    if !guard || A_LastError = 183
        ExitApp
    mode := MonitorGetCount() > 1 ? 1 : 4
    rc := DllCall("User32\SetDisplayConfig", "UInt", 0, "Ptr", 0, "UInt", 0, "Ptr", 0, "UInt", 0x80 | mode)
    Sleep 1800
    if rc || (MonitorGetCount() > 1) != (mode = 4) {
        FileAppend(FormatTime(, "yyyy-MM-dd HH:mm:ss") " Display switch failed: " rc "`n", A_ScriptDir "\window-toggle.log", "UTF-8")
        ExitApp 1
    }
    ExitApp 0
}

apps := Map(
    "netflix-window", ["msedge.exe", "4DF9E0F8.Netflix_mcm4njqhnhss8!Netflix.App"],
    "chatgpt-window", ["ChatGPT.exe", "OpenAI.Codex_2p2nqsd0c76g0!App"],
    "chrome-window", ["chrome.exe", ""],
    "spotify-window", ["Spotify.exe", "SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"],
    "telegram-window", ["Telegram.exe", "TelegramMessengerLLP.TelegramDesktop_t4vj0pshhgkwm!Telegram.TelegramDesktop.Store"]
)
if A_Args.Length != 1 || !apps.Has(A_Args[1])
    ExitApp 2
app := apps[A_Args[1]]
gate := DllCall("CreateMutex", "Ptr", 0, "Int", false, "Str", "Local\PhoneBoxToggle-" app[1], "Ptr")
try {
    result := DllCall("WaitForSingleObject", "Ptr", gate, "UInt", 12000)
    if result != 0 && result != 0x80
        throw Error("Another press is still being processed.")
    try ToggleWindow(app[1], app[2])
    finally DllCall("ReleaseMutex", "Ptr", gate)
} catch Error as e {
    FileAppend(FormatTime(, "yyyy-MM-dd HH:mm:ss") " " app[1] " " e.Message "`n",
        A_ScriptDir "\window-toggle.log", "UTF-8")
    ExitApp 1
} finally {
    DllCall("CloseHandle", "Ptr", gate)
}
WindowAppId(hwnd) {
    static iid := Guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
    static key := AppIdKey() ; PKEY_AppUserModel_ID
    if DllCall("shell32\SHGetPropertyStoreForWindow", "Ptr", hwnd, "Ptr", iid, "Ptr*", &store := 0, "Int") < 0
        return ""
    value := Buffer(24, 0)
    try {
        ComCall(5, store, "Ptr", key, "Ptr", value)
        return NumGet(value, 0, "UShort") = 31 ? StrGet(NumGet(value, 8, "Ptr")) : ""
    } finally {
        DllCall("ole32\PropVariantClear", "Ptr", value)
        ObjRelease(store)
    }
}

AppIdKey() {
    key := Guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}", 20)
    NumPut("UInt", 5, key, 16)
    return key
}

Guid(text, size := 16) {
    bytes := Buffer(size, 0)
    DllCall("ole32\CLSIDFromString", "WStr", text, "Ptr", bytes)
    return bytes
}

AppWindow(exe, appId) {
    DetectHiddenWindows true
    other := 0
    selector := "ahk_exe " exe
    for hwnd in WinGetList(selector) {
        try {
            if !DllCall("IsWindowVisible", "Ptr", hwnd) || (WinGetExStyle(hwnd) & 0x80)
                continue
            if DllCall("GetAncestor", "Ptr", hwnd, "UInt", 3, "Ptr") != hwnd || !WinGetTitle(hwnd)
                continue
            if exe = "chrome.exe" && WinGetClass(hwnd) != "Chrome_WidgetWin_1"
                continue
            if exe = "msedge.exe" && WindowAppId(hwnd) != appId
                continue
            cloaked := 0
            DllCall("dwmapi\DwmGetWindowAttribute", "Ptr", hwnd, "UInt", 14, "UInt*", &cloaked, "UInt", 4)
            if !cloaked
                return hwnd
            if !other && (cloaked & 2)
                other := hwnd
        }
    }
    return other
}

FocusWorkspace(hwnd) {
    DetectHiddenWindows true
    desktop := ComObject("{AA509086-5CA9-4C25-8F95-589D3C07B48A}", "{A5CD92FF-29BE-454C-8D04-D82879FB3F1B}")
    ComCall(3, desktop, "Ptr", hwnd, "Int*", &current := 0)
    if current
        return
    msg := DllCall("RegisterWindowMessageW", "Str", "PhoneBox.FocusWorkspace.v1", "UInt")
    SetTitleMatchMode 2
    if manager := WinExist("Ubuntu-Desktops.ahk ahk_class AutoHotkey") {
        try {
            PostMessage(msg, hwnd, 0,, manager)
            if !current {
                deadline := A_TickCount + 1200
                loop {
                    Sleep 15
                    ComCall(3, desktop, "Ptr", hwnd, "Int*", &current)
                    if current
                        return
                } until A_TickCount >= deadline
            }
        }
    }
    ; Without the helper, let Explorer activate the existing window.
}


ToggleWindow(exe, appId) {
    hwnd := AppWindow(exe, appId)
    if !hwnd {
        if appId
            Run('explorer.exe "shell:AppsFolder\' appId '"')
        else
            Run('"' A_ProgramFiles '\Google\Chrome\Application\chrome.exe" --profile-directory=Default')
        deadline := A_TickCount + 10000
        while !(hwnd := AppWindow(exe, appId)) && A_TickCount < deadline
            Sleep 75
        if !hwnd
            throw Error("The application did not show a window.")
    } else if DllCall("GetAncestor", "Ptr", WinExist("A"), "UInt", 3, "Ptr") = hwnd && WinGetMinMax(hwnd) != -1 {
        WinMinimize(hwnd)
        return
    }
    ; WinActivate restores a minimized window to its previous size.
    FocusWorkspace(hwnd)
    WinActivate(hwnd)
    if !WinWaitActive(hwnd,, 2)
        throw Error("The window did not become active.")
}
