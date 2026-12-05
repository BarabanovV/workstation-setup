#Requires AutoHotkey v2.0
#SingleInstance Off
#NoTrayIcon

apps := Map(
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

AppWindow(exe) {
    if exe = "chrome.exe"
        return ChromeWindow()
    ; Topmost ordinary window first, including minimized windows but excluding tray helpers.
    for hwnd in WinGetList("ahk_exe " exe) {
        try {
            if !(WinGetExStyle(hwnd) & 0x80) && DllCall("GetAncestor", "Ptr", hwnd, "UInt", 3, "Ptr") = hwnd
                return hwnd
        }
    }
    return 0
}

ChromeWindow() {
    ; A window on another desktop is cloaked, but still has WS_VISIBLE.
    DetectHiddenWindows true
    other := 0
    for hwnd in WinGetList("ahk_class Chrome_WidgetWin_1 ahk_exe chrome.exe") {
        try {
            if !DllCall("IsWindowVisible", "Ptr", hwnd) || (WinGetExStyle(hwnd) & 0x80)
                continue
            if DllCall("GetAncestor", "Ptr", hwnd, "UInt", 3, "Ptr") != hwnd || !WinGetTitle(hwnd)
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

SwitchToChromeDesktop(hwnd) {
    desktop := ComObject("{AA509086-5CA9-4C25-8F95-589D3C07B48A}", "{A5CD92FF-29BE-454C-8D04-D82879FB3F1B}")
    current := 0
    ComCall(3, desktop, "Ptr", hwnd, "Int*", &current)
    if current
        return
    id := Buffer(16)
    ComCall(4, desktop, "Ptr", hwnd, "Ptr", id)
    target := ""
    Loop 16
        target .= Format("{:02X}", NumGet(id, A_Index - 1, "UChar"))
    key := "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\VirtualDesktops"
    ids := RegRead(key, "VirtualDesktopIDs")
    Loop StrLen(ids) // 32 {
        from := InStr(ids, RegRead(key, "CurrentVirtualDesktop"))
        dest := InStr(ids, target)
        if !from || !dest || from = dest
            break
        SendEvent(from < dest ? "^#{Right}" : "^#{Left}")
        deadline := A_TickCount + 1200
        while InStr(ids, RegRead(key, "CurrentVirtualDesktop")) = from && A_TickCount < deadline
            Sleep 20
        if InStr(ids, RegRead(key, "CurrentVirtualDesktop")) = from
            break
        Sleep 150
    }
    ComCall(3, desktop, "Ptr", hwnd, "Int*", &current)
    if !current
        throw Error("Chrome desktop did not become active.")
}

ToggleWindow(exe, appId) {
    hwnd := AppWindow(exe)
    if !hwnd {
        if appId
            Run('explorer.exe "shell:AppsFolder\' appId '"')
        else
            Run('"' A_ProgramFiles '\Google\Chrome\Application\chrome.exe" --profile-directory=Default')
        deadline := A_TickCount + 10000
        while !(hwnd := AppWindow(exe)) && A_TickCount < deadline
            Sleep 75
        if !hwnd
            throw Error("The application did not show a window.")
    } else if DllCall("GetAncestor", "Ptr", WinExist("A"), "UInt", 3, "Ptr") = hwnd && WinGetMinMax(hwnd) != -1 {
        WinMinimize(hwnd)
        return
    }
    ; WinActivate restores a minimized window to its previous size.
    if exe = "chrome.exe"
        SwitchToChromeDesktop(hwnd)
    WinActivate(hwnd)
    if !WinWaitActive(hwnd,, 2)
        throw Error("The window did not become active.")
}
