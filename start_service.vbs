' Yinyu recsys service watchdog - silent auto-start + self-heal + log.
' Keeps port 8022 alive: checks every 15s; if not listening, (re)starts the
' service. Output (startup line, any traceback) is appended to output\service.log.
' Uses python.exe (hidden window) so stdout/stderr are capturable by cmd redirect.
Set ws = CreateObject("WScript.Shell")
proj = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
ws.CurrentDirectory = proj
port = 8022
py = "C:\Users\15044\AppData\Local\Programs\Python\Python38\python.exe"
svcLog = proj & "output\service.log"
marker = ws.ExpandEnvironmentStrings("%TEMP%") & "\yinyu_port_check.txt"
Set fso = CreateObject("Scripting.FileSystemObject")
If Not fso.FolderExists(proj & "output") Then fso.CreateFolder(proj & "output")

Function IsListening()
  ws.Run "cmd /c netstat -ano | findstr :" & port & " > """ & marker & """", 0, True
  Dim f, txt
  txt = ""
  If fso.FileExists(marker) Then
    Set f = fso.OpenTextFile(marker, 1)
    If Not f.AtEndOfStream Then txt = f.ReadAll
    f.Close
    fso.DeleteFile marker
  End If
  IsListening = (InStr(1, txt, "LISTENING", 1) > 0)
End Function

Sub StartService()
  ' No outer quotes: paths have no spaces, and cmd must parse >> and 2>&1 as
  ' redirects (a quoted cmd /c string would pass them to python as arguments).
  ' -u: unbuffered stdout/stderr so startup lines and any traceback reach the log.
  ws.Run "cmd /c " & py & " -u " & proj & "src\service.py --port " & port & " >> " & svcLog & " 2>&1", 0, False
End Sub

If Not IsListening() Then StartService()

' Watchdog loop: self-heal if the service dies.
Do While True
  WScript.Sleep 15000
  If Not IsListening() Then StartService()
Loop
