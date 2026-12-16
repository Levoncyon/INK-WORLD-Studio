param([Parameter(Mandatory)][string]$Exe, [string]$Output = "build\smoke")
$ErrorActionPreference = "Stop"
$exePath = (Resolve-Path -LiteralPath $Exe).Path
$folder = (New-Item -ItemType Directory -Force -Path $Output).FullName
if (Get-ChildItem -LiteralPath $folder) { throw "Choose a fresh test folder" }
foreach ($phase in "first","restart") {
    $info = [System.Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $exePath
    $info.WorkingDirectory = $folder
    $info.Arguments = '--self-test "'+$folder+'" '+$phase
    $info.UseShellExecute = $false
    $info.EnvironmentVariables["PATH"] = "$env:SystemRoot\System32;$env:SystemRoot"
    foreach ($key in "VIRTUAL_ENV","PYTHONHOME","PYTHONPATH","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH") {
        $info.EnvironmentVariables.Remove($key)
    }
    $process = [System.Diagnostics.Process]::Start($info)
    if (!$process.WaitForExit(150000)) { throw "Test timed out. Inspect the application window." }
    $record = Get-Content -Raw -LiteralPath (Join-Path $folder "$phase.json") | ConvertFrom-Json
    $record
    if ($process.ExitCode -ne 0 -or !$record.passed -or !$record.frozen) { throw "Check failed" }
}
