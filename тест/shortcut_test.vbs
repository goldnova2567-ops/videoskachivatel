Set shell = CreateObject("WScript.Shell")
lnk = shell.CreateShortcut("F:\AI\12-Приложения\Видеоскачиватель\тест\Ярлык-тест.lnk")
lnk.TargetPath = "F:\AI\12-Приложения\Видеоскачиватель\dist\Видеоскачиватель.exe"
lnk.WorkingDirectory = "F:\AI\12-Приложения\Видеоскачиватель"
lnk.Save
WScript.Echo "shortcut created"
