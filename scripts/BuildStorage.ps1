# Storage checks for optional development builds only. Never called by the client.
function Assert-BuildBudget {
    param([long]$Bytes, [long]$SystemFree, [string]$Project)
    if ($SystemFree -lt 100GB) {
        Write-Warning 'Less than 100 GiB free on C:. Check space before a large build.'
    }
    if ($Bytes -ge 2GB) {
        throw "$Project has reached 2 GiB of managed outputs. Pause optional builds for Peter's review."
    }
    if ($Bytes -ge 1GB) {
        Write-Warning "$Project has at least 1 GiB of managed outputs. Review completed runs."
    }
}

function Get-BuildRunPath {
    param(
        [Parameter(Mandatory)][ValidateSet('Kubo-Note','Local-Dictation')][string]$Project,
        [string]$Root = 'D:\AI\build'
    )
    $projectDir = [IO.DirectoryInfo]::new((Join-Path $Root $Project))
    for ($parent = $projectDir; $null -ne $parent; $parent = $parent.Parent) {
        $entry = Get-Item -LiteralPath $parent.FullName -Force -ErrorAction SilentlyContinue
        if ($entry -and ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Build output cannot use a junction or symbolic link: $parent"
        }
    }
    $bytes = 0L
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    if ($projectDir.Exists) { $pending.Push($projectDir) }
    while ($pending.Count) {
        foreach ($item in $pending.Pop().EnumerateFileSystemInfos()) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if ($item -is [IO.DirectoryInfo]) { $pending.Push($item) }
            else { $bytes += $item.Length }
        }
    }
    Assert-BuildBudget -Bytes $bytes -SystemFree ([IO.DriveInfo]::new('C').AvailableFreeSpace) -Project $Project
    $id = (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,12)
    return (Join-Path $projectDir.FullName $id)
}
