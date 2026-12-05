#Requires AutoHotkey v2.0
#SingleInstance Off
#NoTrayIcon

; PhoneBox launches this small dispatcher without a console window.
if A_Args.Length != 2
    ExitApp 2
action := A_Args[1]
runtime := EnvGet("USERPROFILE") "\.cache\codex-runtimes\codex-primary-runtime\dependencies"
if !RegExMatch(action, "^(screen|sync|music|off)$")
    ExitApp 2
port := 0
try port := CorePort()
node := EnvGet("SKYDIMO_NODE")
if !node
    node := A_ProgramFiles "\nodejs\node.exe"
if !FileExist(node)
    node := runtime "\node\bin\node.exe"
if !FileExist(node)
    ExitApp 3
Run('"' node '" "' A_Args[2] '" ' action ' ' port, , "Hide")

CorePort() {
    pid := ProcessExist("skydimo-core.exe")
    if !pid || ProcessGetPath(pid) != A_ProgramFiles "\Skydimo\skydimo-core.exe"
        return 0
    ; IPv4 TCP_TABLE_OWNER_PID_LISTENER. Each row has six DWORDs.
    size := 0
    loop 3 {
        table := Buffer(size)
        result := DllCall("iphlpapi\GetExtendedTcpTable", "Ptr", size ? table.Ptr : 0,
            "UInt*", &size, "Int", false, "UInt", 2, "UInt", 3, "UInt", 0)
        if result = 122
            continue
        if result != 0
            return 0
        loop NumGet(table, 0, "UInt") {
            row := 4 + (A_Index - 1) * 24
            if NumGet(table, row + 20, "UInt") != pid || NumGet(table, row + 4, "UInt") != 0x0100007F
                continue
            port := DllCall("ws2_32\ntohs", "UShort", NumGet(table, row + 8, "UShort"), "UShort")
            if port && port != 38967
                return port
        }
        break
    }
    return 0
}
