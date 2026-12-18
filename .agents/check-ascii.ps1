# Count non-ASCII characters in the VibeUE plugin source.
# Run from the project folder: powershell -NoProfile -ExecutionPolicy Bypass -File .agents\check-ascii.ps1
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\Plugins\VibeUE\Source')).Path
$files = Get-ChildItem $root -Recurse -Include *.cpp,*.h,*.cs -File
$total = 0
foreach ($f in $files) {
    $text = [System.IO.File]::ReadAllText($f.FullName)
    $count = ([regex]::Matches($text, '[^\x00-\x7F]')).Count
    if ($count -gt 0) {
        $total += $count
        Write-Output ('{0}  {1}' -f $count, $f.FullName.Substring($root.Length + 1))
    }
}
Write-Output ('files: {0}   non-ascii characters: {1}' -f $files.Count, $total)
if ($total -eq 0) { exit 0 } else { exit 1 }