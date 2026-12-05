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
    ; Topmost ordinary window first, including minimized windows but excluding tray helpers.
    for hwnd in WinGetList("ahk_exe " exe) {
        try {
            if !(WinGetExStyle(hwnd) & 0x80) && DllCall("GetAncestor", "Ptr", hwnd, "UInt", 3, "Ptr") = hwnd
                return hwnd
        }
    }
    return 0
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
    WinActivate(hwnd)
    if !WinWaitActive(hwnd,, 2)
        throw Error("The window did not become active.")
}
