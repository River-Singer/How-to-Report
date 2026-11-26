# Private backend for presentation_powerpoint.py. All outputs are isolated copies.
param([Parameter(Mandatory=$true)][string]$RequestPath)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$request = Get-Content -LiteralPath $RequestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$output = [IO.Path]::GetFullPath($request.output)
$inputCopy = [IO.Path]::GetFullPath($request.input)
if ($inputCopy -ne (Join-Path $output 'input.pptx')) { throw 'Expected isolated input.pptx.' }
if (Test-Path -LiteralPath (Join-Path $output 'observation.json')) { throw 'Observation already exists.' }
$hasher = [Security.Cryptography.SHA256]::Create()
try { $inputHash = [BitConverter]::ToString($hasher.ComputeHash([IO.File]::ReadAllBytes($inputCopy))).Replace('-', '').ToLowerInvariant() }
finally { $hasher.Dispose() }
if ($inputHash -ne $request.input_sha256) {
    throw 'Isolated input hash mismatch.'
}
$application = $null
$presentation = $null
$ownedProcess = $null
$mutex = [Threading.Mutex]::new($false, 'Local\HTR.PowerPointCollector')
$acquired = $false
$failed = $false
$receipt = [ordered]@{status='started'; cleanup='not-started'; renders=@(); objects=@()}

function Release-Com($value) {
    if ($null -ne $value -and [Runtime.InteropServices.Marshal]::IsComObject($value)) {
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($value)
    }
}
function Read-Fill($shape, [int]$page) {
    if ($null -eq $shape -or $shape.Type -ne 5) { throw 'Target is not a native freeform.' }
    $fill = $null
    $color = $null
    try {
        $fill = $shape.Fill
        $color = $fill.ForeColor
        $record = [ordered]@{native_id=[string]$shape.Id; page=$page; shape_type=[int]$shape.Type;
            visible=[int]$fill.Visible; fill_type=[int]$fill.Type; color_type=[int]$color.Type;
            transparency=[double]$fill.Transparency; rgb_long=[int]$color.RGB}
        if ($record.visible -ne -1 -or $record.fill_type -ne 1 -or $record.color_type -ne 1 -or
            $record.transparency -ne 0 -or $record.rgb_long -lt 0 -or $record.rgb_long -gt 16777215) {
            throw 'Only explicit opaque solid RGB freeform fill is supported.'
        }
        $rgb = $record.rgb_long
        $record.fill_srgb = '{0:X2}{1:X2}{2:X2}' -f ($rgb -band 255), (($rgb -shr 8) -band 255), (($rgb -shr 16) -band 255)
        return $record
    } finally { Release-Com $color; Release-Com $fill }
}
function Set-Fill($shape, [string]$hex) {
    if ($hex -cnotmatch '^[0-9A-F]{6}$') { throw 'Expected canonical six-digit RGB.' }
    $red = [Convert]::ToInt32($hex.Substring(0,2),16)
    $green = [Convert]::ToInt32($hex.Substring(2,2),16)
    $blue = [Convert]::ToInt32($hex.Substring(4,2),16)
    $fill = $null
    $color = $null
    try {
        $fill = $shape.Fill
        $color = $fill.ForeColor
        $color.RGB = $red -bor ($green -shl 8) -bor ($blue -shl 16)
    } finally { Release-Com $color; Release-Com $fill }
}
function Read-Shape($shape) {
    $record = [ordered]@{id=[string]$shape.Id; name=$shape.Name; type=$shape.Type;
        frame=@($shape.Left,$shape.Top,$shape.Width,$shape.Height); rotation=$shape.Rotation}
    if ($shape.HasTextFrame -eq -1) { $record.text = $shape.TextFrame.TextRange.Text }
    if ($shape.Type -eq 6) {
        $record.children = @()
        for ($index=1; $index -le $shape.GroupItems.Count; $index++) {
            $child = $shape.GroupItems.Item($index)
            try { $record.children += Read-Shape $child } finally { Release-Com $child }
        }
    }
    return $record
}
function Find-Shape($shapes, [string]$nativeId) {
    for ($index=1; $index -le $shapes.Count; $index++) {
        $shape = $shapes.Item($index)
        if ([string]$shape.Id -eq $nativeId) { return $shape }
        if ($shape.Type -eq 6) {
            $found = Find-Shape $shape.GroupItems $nativeId
            if ($null -ne $found) { Release-Com $shape; return $found }
        }
        Release-Com $shape
    }
    return $null
}
function Observe-Page([int]$page, [string]$imageName) {
    $slide = $presentation.Slides.Item($page)
    try {
        $slide.Export((Join-Path $output $imageName), 'PNG', $request.width, $request.height)
        $shapes = @()
        for ($index=1; $index -le $slide.Shapes.Count; $index++) {
            $shape = $slide.Shapes.Item($index)
            try { $shapes += Read-Shape $shape } finally { Release-Com $shape }
        }
        $receipt.renders += [ordered]@{page=$page; path=$imageName}
        $receipt.objects += [ordered]@{page=$page; shapes=$shapes}
    } finally { Release-Com $slide }
}

try {
    $acquired = $mutex.WaitOne(0)
    if (-not $acquired) { throw 'Another HTR PowerPoint collector is active.' }
    if (@(Get-Process POWERPNT -ErrorAction SilentlyContinue).Count -ne 0) {
        throw 'PowerPoint is already running; collection refuses to attach to or close a user instance.'
    }
    $launchTime = Get-Date
    $application = New-Object -ComObject PowerPoint.Application
    $processes = @(Get-Process POWERPNT -ErrorAction Stop)
    if ($processes.Count -ne 1 -or $processes[0].StartTime -lt $launchTime.AddSeconds(-1)) {
        throw 'Cannot establish ownership of the PowerPoint process; it will not be closed.'
    }
    $ownedProcess = $processes[0]
    $receipt.owned_process_id = $ownedProcess.Id
    $receipt.cleanup = 'owned-instance-open'
    $application.DisplayAlerts = 1
    $application.AutomationSecurity = 3
    $receipt.host = [ordered]@{name='Microsoft PowerPoint'; version=[string]$application.Version;
        build=[string]$ownedProcess.MainModule.FileVersionInfo.FileVersion;
        platform=[Environment]::OSVersion.VersionString; fonts='unknown'}
    $receipt.repair_dialog_observation = 'unknown; alerts suppressed, no repair-dialog detection'
    $readOnly = -1
    if ($request.mode -in @('edit-text', 'edit-fill')) { $readOnly = 0 }
    $presentation = $application.Presentations.Open($inputCopy, $readOnly, 0, 0)
    if ($presentation.Slides.Count -ne $request.page_count) { throw 'Public slide count differs from input ZIP.' }
    $receipt.slide_size_pt = @($presentation.PageSetup.SlideWidth,$presentation.PageSetup.SlideHeight)
    if ($request.mode -eq 'render') {
        for ($page=1; $page -le $presentation.Slides.Count; $page++) {
            Observe-Page $page ('slide-{0:d3}.png' -f $page)
        }
    } elseif ($request.mode -in @('edit-text', 'edit-fill')) {
        $operation = $request.operation
        $slide = $presentation.Slides.Item($operation.page)
        $shape = Find-Shape $slide.Shapes $operation.native_id
        try {
            if ($request.mode -eq 'edit-fill') {
                if ($operation.property -ne 'solid_fill_srgb') { throw 'Unexpected fill property.' }
                $receipt.before_fill = Read-Fill $shape ([int]$slide.SlideIndex)
                if ($receipt.before_fill.fill_srgb -cne $operation.before) { throw 'Target before fill differs from explicit expectation.' }
                Set-Fill $shape $operation.after
                $receipt.after_fill = Read-Fill $shape ([int]$slide.SlideIndex)
                if ($receipt.after_fill.fill_srgb -cne $operation.after) { throw 'Fill did not read back after setting.' }
            } else {
                if ($null -eq $shape -or $shape.HasTextFrame -ne -1) { throw 'Target is not an editable text shape.' }
                $receipt.before_text = $shape.TextFrame.TextRange.Text
                if ($receipt.before_text -cne $operation.before) { throw 'Target before text differs from explicit expectation.' }
                $shape.TextFrame.TextRange.Text = $operation.after
            }
        } finally { Release-Com $shape; Release-Com $slide }
        $saved = Join-Path $output 'edited-copy.pptx'
        if (Test-Path -LiteralPath $saved) { throw 'Edited output already exists.' }
        $presentation.SaveAs($saved, 24)
        $presentation.Close()
        Release-Com $presentation
        $presentation = $null
        $receipt.closed_before_reopen = $true
        $presentation = $application.Presentations.Open($saved, -1, 0, 0)
        $slide = $presentation.Slides.Item($operation.page)
        $shape = Find-Shape $slide.Shapes $operation.native_id
        try {
            if ($request.mode -eq 'edit-fill') {
                $receipt.reopened_fill = Read-Fill $shape ([int]$slide.SlideIndex)
                if ($receipt.reopened_fill.fill_srgb -cne $operation.after) { throw 'Reopened fill differs from requested edit.' }
            } else {
                if ($null -eq $shape -or $shape.HasTextFrame -ne -1) { throw 'Reopened object identity was not preserved.' }
                $receipt.reopened_text = $shape.TextFrame.TextRange.Text
                if ($receipt.reopened_text -cne $operation.after) { throw 'Reopened text differs from requested edit.' }
            }
        } finally { Release-Com $shape; Release-Com $slide }
        Observe-Page $operation.page 'edited-page.png'
    } else { throw 'Unknown host operation.' }
    $receipt.status = 'completed'
} catch {
    $failed = $true
    $receipt.status = 'failed'
    $receipt.error = $_.Exception.Message
} finally {
    try {
        if ($null -ne $presentation) { $presentation.Close(); Release-Com $presentation }
        if ($null -ne $application -and $null -ne $ownedProcess) {
            # Never terminate processes by name; Quit only the verified new COM instance.
            if ($application.Presentations.Count -ne 0) {
                throw 'Another presentation is now open; refusing to close its PowerPoint instance.'
            }
            $application.Quit()
            $receipt.cleanup = 'owned-instance-closed'
        }
    } catch {
        $failed = $true
        $receipt.cleanup = 'failed'
        $receipt.cleanup_error = $_.Exception.Message
    }
    Release-Com $application
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
    if ($receipt.cleanup -eq 'owned-instance-closed' -and -not $ownedProcess.WaitForExit(1000)) {
        # Remaining PowerShell RCWs can hold Office until this process exits.
        # The Python caller independently confirms exit after this backend returns.
        $receipt.cleanup = 'quit-requested-exit-pending'
    }
    if ($acquired) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
    $receipt | ConvertTo-Json -Depth 70 | Set-Content -LiteralPath (Join-Path $output 'observation.json') -Encoding UTF8
}
if ($failed) { Write-Error ($receipt | ConvertTo-Json -Depth 4); exit 1 }
