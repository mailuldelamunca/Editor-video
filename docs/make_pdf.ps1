# Refacere manuale PDF din docs\manual\Manual_RO.html si Manual_EN.html (Microsoft Edge, fara instalari).
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
foreach ($lang in "RO", "EN") {
    $html = "file:///" + ((Join-Path $here "manual\Manual_$lang.html") -replace '\\', '/')
    $pdf = Join-Path $here "Manual_Editor_Video_$lang.pdf"
    & $edge --headless=new --disable-gpu --no-pdf-header-footer --print-to-pdf="$pdf" $html | Out-Null
    Write-Host "scris $pdf"
}
