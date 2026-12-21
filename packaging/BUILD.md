# Building the Windows x64 installer

Use a clean Windows x64 build workspace with Git, uv, and Inno Setup 7.1.1. Check the official tool signatures and hashes. The paths below assume the working directory is the repository root and the sibling build folders do not exist. Use a clean checkout so no extra application files match the installer wildcards.

```powershell
$env:UV_PYTHON_INSTALL_DIR = [IO.Path]::GetFullPath("$PWD\..\runtime")
uv python install 3.11.18 --no-bin
$rt = "$env:UV_PYTHON_INSTALL_DIR\cpython-3.11.18-windows-x86_64-none"
uv pip install --python "$rt\python.exe" --target ..\bundled-deps --only-binary :all: --no-deps -r requirements.txt
./packaging/desktop.ps1 -OutputPath ../desktop
ISCC.exe packaging\setup.iss
```

The desktop build uses the .NET Framework 4.8 toolchain and a SHA-256 pinned WebView2 SDK from NuGet. Install the Evergreen WebView2 Runtime on the test PC. Check that closing the window ends its private Python process.

The installer is written to `../../outputs`. The build includes Python and pinned dependencies with their license files. No Stata files, local settings, API keys or Git data should be packaged. Verify the output in an isolated user directory using the installer switches `/CHECKBUILD=1 /NOICONS /VERYSILENT /DIR=<absolute-new-test-path>`. This disables registration and shortcuts for the smoke test. Start the installed runtime with `StataPilot.exe`. Check the Stata connection, notebook and document exports. Publish the SHA-256 for the exact distributed binary. No signing key is provided.
The Windows workflow uses packaging/build.ps1 on a clean checkout. It packages a git archive of HEAD, checks compiler integrity, and uploads one unsigned installer. Signing requires separate approval.
