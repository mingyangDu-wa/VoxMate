# VoxMate autostart — user-level, no admin required
# Creates a .vbs launcher in the Startup folder that runs silently

$startupDir = [Environment]::GetFolderPath('Startup')
$vbsPath = Join-Path $startupDir 'VoxMateServices.vbs'
$batPath = 'D:\VoxMate-Samples\start_services.bat'

# VBS wrapper: runs the batch file silently (no console window)
$vbsContent = @"
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run """$batPath""", 0, False
"@

# Write the VBS launcher
Set-Content -Path $vbsPath -Value $vbsContent -Encoding ASCII

Write-Host "Startup entry created: $vbsPath"
Write-Host "Services will auto-start on next logon."

# Also run now (first time)
Write-Host "Starting services now..."
& cmd.exe /c $batPath
