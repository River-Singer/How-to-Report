param(
    [Parameter(Mandatory=$true)][string]$PptxPath,
    [Parameter(Mandatory=$true)][string]$OutputJson,
    [string]$ExportPngDir = "",
    [string]$ResavePath = "",
    [string]$ContactSheetPath = "",
    [int]$ContactCols = 4
)

$ErrorActionPreference = "Stop"
$absPptx = (Resolve-Path $PptxPath).Path
$ppt = $null
$pres = $null
$pres2 = $null

function Inspect-Shape {
    param($sh, [double]$slideW, [double]$slideH, [string]$prefix = "")
    $results = @()
    $shType = [int]$sh.Type
    # msoGroup == 6: recurse into GroupItems to inspect nested native shapes & text frames
    if ($shType -eq 6) {
        $gName = [string]$sh.Name
        foreach ($child in $sh.GroupItems) {
            $results += Inspect-Shape -sh $child -slideW $slideW -slideH $slideH -prefix ($prefix + $gName + "/")
        }
        return $results
    }
    $left = [math]::Round([double]$sh.Left, 2)
    $top = [math]::Round([double]$sh.Top, 2)
    $w = [math]::Round([double]$sh.Width, 2)
    $h = [math]::Round([double]$sh.Height, 2)
    $isConn = $false
    $beginConn = $false
    $endConn = $false
    try {
        if ($sh.Connector -ne 0) {
            $isConn = $true
            $beginConn = ($sh.ConnectorFormat.BeginConnected -ne 0)
            $endConn = ($sh.ConnectorFormat.EndConnected -ne 0)
        }
    } catch {}
    $hasText = $false
    $lineCount = 0
    $boundW = $null
    $boundH = $null
    $textPreview = ""
    $overflow = $false
    try {
        if ($sh.HasTextFrame -ne 0 -and $sh.TextFrame2.HasText -ne 0) {
            $hasText = $true
            $tr = $sh.TextFrame2.TextRange
            $textPreview = ($tr.Text -replace "\r|\n", " | ")
            if ($textPreview.Length -gt 80) { $textPreview = $textPreview.Substring(0, 80) + "..." }
            $lineCount = [int]$tr.Lines().Count
            $boundW = [math]::Round([double]$tr.BoundWidth, 2)
            $boundH = [math]::Round([double]$tr.BoundHeight, 2)
            if (($boundW -gt ($w + 8.0)) -or ($boundH -gt ($h + 8.0))) {
                $overflow = $true
            }
        }
    } catch {}
    $outOfSlide = ($left -lt -3.0) -or ($top -lt -3.0) -or (($left + $w) -gt ($slideW + 5.0)) -or (($top + $h) -gt ($slideH + 5.0))
    $results += [PSCustomObject][ordered]@{
        name = ($prefix + [string]$sh.Name)
        type = $shType
        left_pt = $left
        top_pt = $top
        width_pt = $w
        height_pt = $h
        out_of_slide = $outOfSlide
        is_connector = $isConn
        begin_connected = $beginConn
        end_connected = $endConn
        has_text = $hasText
        line_count = $lineCount
        bound_width_pt = $boundW
        bound_height_pt = $boundH
        text_overflow = $overflow
        text_preview = $textPreview
    }
    return $results
}

try {
    $ppt = New-Object -ComObject PowerPoint.Application
    $pres = $ppt.Presentations.Open($absPptx, 0, 0, 0)

    $slideW = [double]$pres.PageSetup.SlideWidth
    $slideH = [double]$pres.PageSetup.SlideHeight

    if ($ExportPngDir -ne "") {
        New-Item -ItemType Directory -Force -Path $ExportPngDir | Out-Null
    }

    $slidesReport = @()
    $totalShapes = 0
    $totalTextShapes = 0
    $totalOverflows = 0
    $totalOutOfSlide = 0
    $totalConnectors = 0
    $totalConnected = 0

    foreach ($slide in $pres.Slides) {
        $idx = [int]$slide.SlideIndex
        $pngPath = $null
        if ($ExportPngDir -ne "") {
            $pngPath = Join-Path (Resolve-Path $ExportPngDir).Path ("slide_{0:D2}.png" -f $idx)
            $slide.Export($pngPath, "PNG", 1280, 720)
        }
        $shapesInfo = @()
        foreach ($sh in $slide.Shapes) {
            $shapesInfo += Inspect-Shape -sh $sh -slideW $slideW -slideH $slideH
        }
        $sShapes = $shapesInfo.Count
        $sText = @($shapesInfo | Where-Object { $_.has_text }).Count
        $sOverflow = @($shapesInfo | Where-Object { $_.text_overflow }).Count
        $sOut = @($shapesInfo | Where-Object { $_.out_of_slide }).Count
        $sConn = @($shapesInfo | Where-Object { $_.is_connector }).Count
        $sConnFull = @($shapesInfo | Where-Object { $_.is_connector -and $_.begin_connected -and $_.end_connected }).Count

        $totalShapes += $sShapes
        $totalTextShapes += $sText
        $totalOverflows += $sOverflow
        $totalOutOfSlide += $sOut
        $totalConnectors += $sConn
        $totalConnected += $sConnFull

        $slidesReport += [PSCustomObject][ordered]@{
            slide_index = $idx
            top_level_shapes = [int]$slide.Shapes.Count
            leaf_shape_count = $sShapes
            text_shape_count = $sText
            connector_count = $sConn
            fully_connected_connectors = $sConnFull
            text_overflow_count = $sOverflow
            out_of_slide_count = $sOut
            png_path = $pngPath
            shapes = $shapesInfo
        }
    }

    $reopenOk = $false
    $reopenSlideCount = 0
    if ($ResavePath -ne "") {
        $resaveDir = Split-Path -Parent $ResavePath
        if ($resaveDir -ne "") { New-Item -ItemType Directory -Force -Path $resaveDir | Out-Null }
        $pres.SaveCopyAs($ResavePath)
        $pres.Close()
        $pres = $null
        $pres2 = $ppt.Presentations.Open($ResavePath, 0, 0, 0)
        $reopenSlideCount = [int]$pres2.Slides.Count
        $reopenOk = ($reopenSlideCount -eq $slidesReport.Count)
        $pres2.Close()
        $pres2 = $null
    } else {
        $pres.Close()
        $pres = $null
    }

    $report = [PSCustomObject][ordered]@{
        schema = "how-to-report.powerpoint-com-verification.v1"
        powerpoint_version = [string]$ppt.Version
        source_pptx = $absPptx
        slide_width_pt = $slideW
        slide_height_pt = $slideH
        slide_count = $slidesReport.Count
        total_leaf_shapes = $totalShapes
        total_text_shapes = $totalTextShapes
        total_connectors = $totalConnectors
        total_fully_connected_connectors = $totalConnected
        total_text_overflows = $totalOverflows
        total_out_of_slide = $totalOutOfSlide
        save_reopen_verified = $reopenOk
        reopen_slide_count = $reopenSlideCount
        slides = $slidesReport
    }

    $outDir = Split-Path -Parent $OutputJson
    if ($outDir -ne "") { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
    $report | ConvertTo-Json -Depth 6 | Set-Content -Path $OutputJson -Encoding UTF8

    if ($ContactSheetPath -ne "" -and $ExportPngDir -ne "" -and (Test-Path $ExportPngDir)) {
        Add-Type -AssemblyName System.Drawing
        $pngFiles = Get-ChildItem -Path $ExportPngDir -Filter "slide_*.png" | Sort-Object Name
        if ($pngFiles.Count -gt 0) {
            $cols = [math]::Max(1, $ContactCols)
            $rows = [int][math]::Ceiling($pngFiles.Count / [double]$cols)
            $tw = 520; $th = 293; $pad = 14
            $sheetW = $cols * $tw + ($cols + 1) * $pad
            $sheetH = $rows * $th + ($rows + 1) * $pad
            $bmp = New-Object System.Drawing.Bitmap($sheetW, $sheetH)
            $g = [System.Drawing.Graphics]::FromImage($bmp)
            $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $g.Clear([System.Drawing.Color]::FromArgb(240, 244, 248))
            $borderPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(203, 213, 225), 1)
            $badgeBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(16, 24, 40))
            $textBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
            $font = New-Object System.Drawing.Font("Segoe UI", 10, [System.Drawing.FontStyle]::Bold)
            for ($i = 0; $i -lt $pngFiles.Count; $i++) {
                $rIdx = [int][math]::Floor($i / $cols)
                $cIdx = $i % $cols
                $x0 = $pad + $cIdx * ($tw + $pad)
                $y0 = $pad + $rIdx * ($th + $pad)
                $img = [System.Drawing.Image]::FromFile($pngFiles[$i].FullName)
                $g.DrawImage($img, $x0, $y0, $tw, $th)
                $img.Dispose()
                $g.DrawRectangle($borderPen, $x0, $y0, $tw - 1, $th - 1)
                $g.FillRectangle($badgeBrush, $x0 + $tw - 52, $y0 + $th - 24, 52, 24)
                $lbl = ("S{0:D2}" -f ($i + 1))
                $g.DrawString($lbl, $font, $textBrush, $x0 + $tw - 44, $y0 + $th - 21)
            }
            $csDir = Split-Path -Parent $ContactSheetPath
            if ($csDir -ne "") { New-Item -ItemType Directory -Force -Path $csDir | Out-Null }
            $bmp.Save($ContactSheetPath, [System.Drawing.Imaging.ImageFormat]::Png)
            $font.Dispose(); $textBrush.Dispose(); $badgeBrush.Dispose(); $borderPen.Dispose(); $g.Dispose(); $bmp.Dispose()
        }
    }

    Write-Output ("COM_VERIFY_OK pp_ver=" + $report.powerpoint_version + " slides=" + $report.slide_count + " leaf_shapes=" + $report.total_leaf_shapes + " text_shapes=" + $report.total_text_shapes + " overflows=" + $report.total_text_overflows + " out_of_slide=" + $report.total_out_of_slide + " reopen=" + $report.save_reopen_verified)
}
finally {
    if ($pres2 -ne $null) { try { $pres2.Close() } catch {} }
    if ($pres -ne $null) { try { $pres.Close() } catch {} }
    if ($ppt -ne $null) {
        try { $ppt.Quit() } catch {}
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($ppt) | Out-Null
    }
}
