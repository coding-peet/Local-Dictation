[CmdletBinding()]
param([ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Environment = 'pala_note_bridge')

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'BuildStorage.ps1')
$run = Get-BuildRunPath -Project Kubo-Note
$previous = $env:PLATFORMIO_BUILD_DIR
$originalPath = $env:Path
try {
    # Leave room for PlatformIO's toolchain paths under cmd.exe's 8191 character limit.
    if ($originalPath.Length -gt 7000) {
        $tools = @("$env:SystemRoot\System32", $env:SystemRoot)
        if ($env:VIRTUAL_ENV) { $tools += Join-Path $env:VIRTUAL_ENV 'Scripts' }
        foreach ($command in 'py.exe', 'git.exe') {
            $exe = Get-Command $command -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($exe) { $tools += Split-Path $exe.Source -Parent }
        }
        $env:Path = $tools -join ';'
    }
    $env:PLATFORMIO_BUILD_DIR = Join-Path $run 'firmware'
    Write-Output "Firmware output: $env:PLATFORMIO_BUILD_DIR"
    $note = Join-Path $PSScriptRoot '..\devices\kubo-note'
    py -B -m platformio run --project-dir $note -e $Environment
    if ($LASTEXITCODE -ne 0) { throw 'Firmware build failed.' }
} finally {
    $env:Path = $originalPath
    $env:PLATFORMIO_BUILD_DIR = $previous
}
