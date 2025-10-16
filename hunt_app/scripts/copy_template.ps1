param(
    [string]$sourcePath
)

if (-not $sourcePath) {
    Write-Host "Usage: .\copy_template.ps1 -sourcePath <path-to-docx>"
    exit 1
}

$destDir = Join-Path -Path $PSScriptRoot -ChildPath "..\templates_docx"
$destDir = Resolve-Path $destDir
if (-not (Test-Path $destDir)) { New-Item -ItemType Directory -Path $destDir | Out-Null }

$destPath = Join-Path -Path $destDir -ChildPath (Split-Path $sourcePath -Leaf)
Copy-Item -Path $sourcePath -Destination $destPath -Force
Write-Host "Copied to $destPath"