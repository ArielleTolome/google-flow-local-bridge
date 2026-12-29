@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if "%~1"=="" echo Setting up Flow Local Bridge. The first run downloads the tools into .flow.
if not exist .flow\uv.exe (
    powershell.exe -NoProfile -NonInteractive -Command ^
      "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue';" ^
      "if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $arch='aarch64'; $hash='8499027486706f43a068b484e8ff22cc2eafe84d9207da46de848832544ff404' }" ^
      "else { $arch='x86_64'; $hash='4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f' };" ^
      "$tmp=New-Item -Type Directory -Force -Path (Join-Path .flow ([guid]::NewGuid().ToString()));" ^
      "try { $zip=Join-Path $tmp 'uv.zip'; Invoke-WebRequest -UseBasicParsing ('https://github.com/astral-sh/uv/releases/download/0.14.0/uv-'+$arch+'-pc-windows-msvc.zip') -OutFile $zip;" ^
      "$digest=[Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($zip));" ^
      "if ([BitConverter]::ToString($digest).Replace('-','') -ne $hash) { throw 'Download verification failed.' };" ^
      "Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($zip,$tmp.FullName);" ^
      "Move-Item -LiteralPath (Join-Path $tmp 'uv.exe') .flow\uv.exe }" ^
      "finally { Remove-Item -LiteralPath $tmp -Recurse -Force }"
    if errorlevel 1 goto failed
)
set "UV_CACHE_DIR=%CD%\.flow\cache"
set "UV_PYTHON_INSTALL_DIR=%CD%\.flow\runtime"
if "%~1"=="" (
    .flow\uv.exe run --no-config --managed-python --python 3.12 --script flow_mcp.py check
    if errorlevel 1 (pause & exit /b 1)
    pause
    exit /b 0
) else (
    .flow\uv.exe run --no-config --managed-python --python 3.12 --script flow_mcp.py %*
    exit /b
)
:failed
echo Setup failed. Check your connection and that the folder is writable. 1>&2
if "%~1"=="" pause
exit /b 1
