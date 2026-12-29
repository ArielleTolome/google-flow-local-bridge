# The release workflow pins these values to the ZIP built in the same run.
& {
    $ErrorActionPreference = 'Stop'
    $tag = '@TAG@'
    $digest = '@SHA256@'
    $url = "https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/$tag/flow-local-bridge.zip"
    $target = Join-Path $HOME 'FlowBridge'
    $cli = Join-Path $target 'flow.cmd'
    Write-Host "Flow Local Bridge $tag"
    if (Test-Path -LiteralPath $target) {
        if (((Get-Item -LiteralPath $target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            !(Test-Path -LiteralPath (Join-Path $target 'bridge-release.json') -PathType Leaf) -or
            !(Test-Path -LiteralPath $cli -PathType Leaf)) {
            throw "Cannot install over $target. Move the existing folder aside first."
        }
        Write-Host "Using your installation in $target"
        $version = & $cli --version
        if ($LASTEXITCODE) { throw "Could not read the installed version in $target." }
        if ($version -ne $tag) {
            & $cli update
            if ($LASTEXITCODE) { throw 'Update failed. Your installation has been kept.' }
        }
    } else {
        Write-Host 'Downloading and verifying the release...'
        $work = Join-Path $HOME ('.flow-install.' + [guid]::NewGuid())
        [void][IO.Directory]::CreateDirectory($work)
        try {
            $zip = Join-Path $work 'bridge.zip'
            (New-Object Net.WebClient).DownloadFile($url, $zip)
            $hash = [Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($zip))
            if ([BitConverter]::ToString($hash).Replace('-', '') -ne $digest) {
                throw 'ZIP verification failed. Nothing installed.'
            }
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            [IO.Compression.ZipFile]::ExtractToDirectory($zip, $work)
            [IO.Directory]::Move((Join-Path $work 'flow-local-bridge'), $target)
        } finally {
            Remove-Item -LiteralPath $work -Recurse -Force
        }
    }
    Write-Host "Preparing Python and media tools in $target. The first run can take a few minutes."
    & $cli setup
    if ($LASTEXITCODE) { throw 'Setup stopped. Fix the error above and run the same command again.' }
}
