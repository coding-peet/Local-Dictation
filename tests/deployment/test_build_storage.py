"""Storage policy tests. No SDK, real client, server or hardware needed."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.name == "nt", "Windows PowerShell required")
class BuildStorageTests(unittest.TestCase):
    def run_check(self, script):
        with tempfile.TemporaryDirectory(prefix="storage-policy-") as root:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "$ErrorActionPreference='Stop'\n. .\\scripts\\BuildStorage.ps1\n" + script + "\nexit 0"],
                cwd=ROOT, env=dict(os.environ, STORAGE_FIXTURE=root),
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_preflight_boundaries(self):
        self.run_check(r"""
$quiet = @(Assert-BuildBudget (1GB-1) 100GB Kubo-Note 3>&1)
$warn = @(Assert-BuildBudget 1GB 100GB Kubo-Note 3>&1)
$low = @(Assert-BuildBudget 0 (100GB-1) Local-Dictation 3>&1)
if ($quiet.Count -or $warn.Count -ne 1 -or $low.Count -ne 1) { throw 'Incorrect warning' }
try { Assert-BuildBudget 2GB 100GB Kubo-Note; throw 'Missing stop' }
catch { if ($_.Exception.Message -notlike '*reached 2 GiB*') { throw } }
""")

    def test_separate_runs_skip_link_targets_and_reject_root_aliases(self):
        self.run_check(r"""
$root = $env:STORAGE_FIXTURE
$outside = New-Item -ItemType Directory -Path "$root\outside"
$note = New-Item -ItemType Directory -Path "$root\Kubo-Note"
[IO.File]::WriteAllText("$note\counted", 'abc')
[IO.File]::WriteAllText("$outside\protected", 'ignored')
$inner = New-Item -ItemType Junction -Path "$note\link" -Target $outside.FullName
$alias = New-Item -ItemType Junction -Path "$root\Local-Dictation" -Target $outside.FullName
function Assert-BuildBudget {
    param($Bytes,$SystemFree,$Project)
    if ($Bytes -ne 3) { throw "Expected three bytes, measured $Bytes" }
}
$a = Get-BuildRunPath Kubo-Note $root
$b = Get-BuildRunPath Kubo-Note $root
if ($a -eq $b -or (Split-Path $a -Parent) -ne $note.FullName) { throw 'Incorrect run path' }
try { Get-BuildRunPath Local-Dictation $root; throw 'Accepted alias' }
catch { if ($_.Exception.Message -notlike '*junction*') { throw } }
""")

    def test_firmware_wrapper_scopes_output_to_one_command(self):
        self.run_check(r"""
$env:PLATFORMIO_BUILD_DIR = 'original'
$longPath = $env:Path + (';C:\synthetic-path' * 500)
$env:Path = $longPath
function Get-ExpectedPath { Join-Path $env:STORAGE_FIXTURE 'firmware' }
function py {
    if ($env:Path.Length -gt 7000) { throw 'Unbounded command path' }
    if ($env:PLATFORMIO_BUILD_DIR -ne (Get-ExpectedPath)) { throw 'Incorrect firmware path' }
    if ($args[-1] -ne 'pala_note_stage3') { throw 'Unexpected environment' }
    $global:LASTEXITCODE = 0
    $global:called = $true
}
$global:called = $false
# Copy the entry point and supply a local allocator to keep this test isolated.
Copy-Item -LiteralPath .\scripts\Build-Note.ps1 -Destination $env:STORAGE_FIXTURE
Set-Content -LiteralPath "$env:STORAGE_FIXTURE\BuildStorage.ps1" -Value 'function Get-BuildRunPath { param($Project) if ($Project -ne "Kubo-Note") { throw "Wrong project" }; $env:STORAGE_FIXTURE }'
& "$env:STORAGE_FIXTURE\Build-Note.ps1" -Environment pala_note_stage3
if ($env:Path -ne $longPath) { throw 'Caller path changed' }
if (-not $global:called -or $env:PLATFORMIO_BUILD_DIR -ne 'original') { throw 'Wrapper error' }
""")


if __name__ == "__main__":
    unittest.main()
