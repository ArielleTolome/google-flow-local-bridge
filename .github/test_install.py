"""Exercise each platform's release installer in a disposable home without network access."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile


windows = os.name == "nt"
template = Path("install.ps1" if windows else "install.sh").read_text()
with tempfile.TemporaryDirectory(prefix="Flow Test ") as folder:
    home = Path(folder)
    target = home / "FlowBridge"
    archive = home / "bridge.zip"
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr("flow-local-bridge/bridge-release.json", "{}")
        package.writestr("flow-local-bridge/flow", 'if [ "$1" = --version ]; then echo v1.0.0; else echo "$1"; fi\n')
        package.writestr("flow-local-bridge/flow.cmd", '@if "%1"=="--version" (echo v1.0.0) else (echo %1)\r\n')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()

    def run(checksum=digest, tag="v1.0.0", success=True):
        script = template.replace("@TAG@", tag).replace("@SHA256@", checksum)
        script = script.replace("https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/$tag/flow-local-bridge.zip",
                                archive.as_uri())
        if windows:
            script = script.replace("$HOME", "$env:HOME")
            installer = home / "install.ps1"
            installer.write_text(script, encoding="ascii")
            command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                       f"iex (New-Object Net.WebClient).DownloadString('{installer.as_uri()}')"]
        else:
            command = ["sh"]
            script = script.replace("--proto '=https'", "--proto '=file'")
        proc = subprocess.run(command, input=script if not windows else "", capture_output=True,
                              env={**os.environ, "HOME": folder}, text=True)
        assert (proc.returncode == 0) == success, (proc.stdout, proc.stderr)
        assert not list(home.glob(".flow-install.*"))
        return proc.stdout

    run("0" * 64, success=False)
    assert not target.exists()
    target.mkdir()
    run(success=False)
    target.rmdir()
    assert "setup" in run()
    saved = target / "my work"
    saved.write_text("keep")
    assert "setup" in run()
    assert "update" in run(tag="v1.1.0")
    assert saved.read_text() == "keep"
    print("Verified fresh install, retry, update, digest mismatch and folder conflict")
