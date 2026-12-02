$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
uv sync --extra gui --group dev
uv run pyinstaller --noconfirm --clean --onefile --windowed --name mumblefix-gui --specpath build --collect-all pynput mumblefix/gui/__main__.py
