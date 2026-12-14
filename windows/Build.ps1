# Windows PowerShell 5.1 / PowerShell 7. Does not modify Community or the SDK.
[CmdletBinding()]
param(
    [string]$Tool,
    [switch]$ForceSteam,
    [switch]$CheckOnly,
    [switch]$PrepareOnly,
    [switch]$All,
    [string]$Selection,
    [ValidateRange(35,190)][int]$LightPercent
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'ShanghaiS20.xml'
$package = 'billtt-scenery-shanghai-s20'
$log = Join-Path $PSScriptRoot 'Build.log'
$output = Join-Path (Join-Path $PSScriptRoot 'Packages') $package

function Find-ShanghaiPackageTool {
    if ($Tool) {
        if (Test-Path -LiteralPath $Tool -PathType Leaf) {
            return (Get-Item -LiteralPath $Tool).FullName
        }
        throw "Package Tool not found at $Tool"
    }
    $roots = @($env:MSFS2024_SDK, $env:MSFS2024_SDK_ROOT, 'C:\MSFS 2024 SDK', 'C:\MSFS2024 SDK')
    foreach ($folder in $roots) {
        if ([string]::IsNullOrWhiteSpace($folder)) { continue }
        $candidate = Join-Path $folder.Trim('"') 'Tools/bin/fspackagetool.exe'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { return $candidate }
    }
    throw 'MSFS 2024 SDK not found. Install it from DevMode > Help, or use Build.cmd -Tool "D:\MSFS 2024 SDK\Tools\bin\fspackagetool.exe".'
}

function Test-ShanghaiSources {
    if (-not (Test-Path -LiteralPath $project -PathType Leaf)) { throw 'Missing ShanghaiS20.xml. Extract the entire ZIP first.' }
    $indexFile = Join-Path $PSScriptRoot 'SourceIndex.json'
    if (-not (Test-Path -LiteralPath $indexFile -PathType Leaf)) { throw 'SourceIndex.json not found. Extract the entire ZIP first.' }
    $index = Get-Content -LiteralPath $indexFile -Raw -Encoding UTF8 | ConvertFrom-Json
    $hash = [System.Security.Cryptography.SHA256]::Create()
    try {
        foreach ($entry in $index.files) {
            $path = Join-Path $PSScriptRoot $entry.path
            if (-not [IO.File]::Exists($path)) { throw "Missing $path" }
            $item = [IO.FileInfo]::new($path)
            if ($item.Length -ne $entry.bytes) { throw "Unexpected size for $path. Check the extraction." }
            if ($CheckOnly) {
                $stream = $item.OpenRead()
                try { $actual = [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-','') }
                finally { $stream.Dispose() }
                if ($actual -ne $entry.sha256) { throw "Checksum mismatch for $path" }
            }
        }
    }
    finally { $hash.Dispose() }
    $scene = Join-Path $PSScriptRoot 'PackageSources/scene'
    $listed = @($index.files | Where-Object { $_.path -match '^PackageSources/scene/.+\.xml$' })
    $actualFiles = @(Get-ChildItem -LiteralPath $scene -Filter '*.xml' -File -Recurse)
    if ($listed.Count -ne $actualFiles.Count) { throw 'Unexpected extra XML in scene. Extract this version into a new directory.' }
    Write-Host ("Verified source files: {0} | Variant: {1} | Buildings: {2}" -f $index.files.Count, $index.variant, $index.buildings)
    return $index
}

function Read-ShanghaiOptions {
    param([object]$Index)
    $off = @{}
    $hide = @{}
    $gain = 100
    $gainSet = $false
    $validGroups = @($Index.groups.PSObject.Properties.Name)
    $default = @($Index.defaultOff)
    if ($All -and $Selection) { throw 'Choose either -All or -Selection.' }
    if ($Selection) {
        $path = (Get-Item -LiteralPath $Selection -ErrorAction Stop).FullName
    }
    else { $path = Join-Path $PSScriptRoot 'Selection.txt' }
    if ($All) { Write-Host 'All authored groups enabled. Ignoring Selection.txt.' }
    elseif (Test-Path -LiteralPath $path -PathType Leaf) {
        Write-Host "Reading $path"
        $lines = @(Get-Content -LiteralPath $path -Encoding UTF8 | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
        if ($lines.Count -lt 1 -or $lines[0] -cne ('SH24 ' + $Index.selectionId)) {
            throw 'Selection.txt does not match this dataset. Export it again with the matching offline viewer.'
        }
        for ($i=1; $i -lt $lines.Count; $i++) {
            $line = $lines[$i]
            if ($line -cmatch '^off ([a-z0-9_]+)$') {
                $group = $Matches[1]
                if ($validGroups -cnotcontains $group) { throw "Unknown group: $group" }
                $off[$group]=$true
            }
            elseif ($line -cmatch '^hide ([1-9][0-9]{0,7})$') {
                $slot = [int]$Matches[1]
                if ($slot -gt [int]$Index.lastCity) { throw "Not an ordinary building: $slot" }
                $hide[$slot]=$true
            }
            elseif ($line -cmatch '^gain ([1-9][0-9]{1,2})$') {
                $gain = [int]$Matches[1]
                if ($gainSet -or $gain -lt 35 -or $gain -gt 190) { throw 'Invalid light gain. Use one value from 35 to 190.' }
                $gainSet=$true
            }
            else { throw "Invalid Selection.txt line: $line" }
        }
    }
    else {
        Write-Host 'SamScene Shanghai City Times preset.'
        foreach ($g in $default) { $off[$g]=$true }
    }
    $active = [int]$Index.buildings
    if ($LightPercent) { $gain = $LightPercent }
    $areas = [int]$Index.masks
    foreach ($g in $off.Keys) {
        $active -= [int]$Index.groups.$g
        $areas -= [int]$Index.groupMasks.$g
    }
    $custom = ($gain -ne 100) -or ($hide.Count -gt 0) -or ((@($off.Keys | Sort-Object) -join ',') -cne (@($default | Sort-Object) -join ','))
    Write-Host "Night light gain: $gain%"
    Write-Host ("Disabled groups: {0} | Individual exclusions requested: {1}" -f (@($off.Keys | Sort-Object) -join ', '),$hide.Count)
    return [PSCustomObject]@{ Off=$off; Hide=$hide; Custom=$custom; Buildings=$active; Masks=$areas; Gain=$gain }
}

function New-ShanghaiScene {
    # No add-on, Community folder, or original SDK input is changed. Only use
    # paths from the project index. Never run viewer output as PowerShell.
    param([object]$Index, [object]$Options)
    if (-not $Options.Custom) {
        Write-Host ("Prepared default project | Buildings: {0} | Polygons: {1}" -f $Options.Buildings,$Options.Masks)
        return $PSScriptRoot
    }
    $outputDir = Join-Path $PSScriptRoot 'Variants'
    $null = [IO.Directory]::CreateDirectory($outputDir)
    $dir = Join-Path $outputDir ('Pick-' + [IO.Path]::GetRandomFileName().Substring(0,8))
    if (Test-Path -LiteralPath $dir) { throw 'Name collision. Please try again.' }
    $null = [IO.Directory]::CreateDirectory($dir)
    $encoder = [Text.UTF8Encoding]::new($false)
    $objects = [regex]::new('(?s)  <SceneryObject instanceId="\{[0-9A-F-]{28}([0-9A-F]{8})\}".*?</SceneryObject>\r?\n')
    # Work only on the local, generated glTF material. The input meshes share
    # a few tints. Cache each multiplier to keep all LODs identical and avoid
    # locale-dependent floating point conversions on Chinese/European Windows.
    $pattern = [regex]::new('"emissiveFactor":\[([0-9.eE+-]+),([0-9.eE+-]+),([0-9.eE+-]+)\]')
    $tints = @{}
    $format = [Globalization.CultureInfo]::InvariantCulture
    $adjusted = 0
    $removed = 0
    $placed = 0
    $areas = 0
    $sceneFiles = 0
    $lastDir = ''
    foreach ($entry in $Index.files) {
        $relative = [string]$entry.path
        if ($relative -match '(^|/)\.\.(/|$)|[:\\]' -or [IO.Path]::IsPathRooted($relative)) { throw 'Unexpected source path' }
        $inputFile = Join-Path $PSScriptRoot $relative
        $relative = $relative -replace '^Optional/','PackageSources/scene/'
        $xml = $relative -cmatch '^PackageSources/scene/sh24_(buildings|exclude)_([a-z0-9_]+)\.xml$'
        if ($xml) {
            $kind = $Matches[1]
            $g = $Matches[2]
            if ($Options.Off.ContainsKey($g)) { continue }
            $sceneFiles++
        }
        $dest = Join-Path $dir $relative
        $parent = [IO.Path]::GetDirectoryName($dest)
        if ($lastDir -ne $parent) {
            $null = [IO.Directory]::CreateDirectory($parent)
            $lastDir = $parent
        }
        if (-not $xml) {
            if ($Options.Gain -ne 100 -and $relative -cmatch '^PackageSources/.+_LOD0[012]\.gltf$') {
                $contents = [IO.File]::ReadAllText($inputFile)
                $match = $pattern.Match($contents)
                if (-not $match.Success -or $match.NextMatch().Success) { throw "Expected one night material in $relative" }
                $key = $match.Value
                if (-not $tints.ContainsKey($key)) {
                    $rgb = foreach ($n in 1,2,3) { [double]::Parse($match.Groups[$n].Value,$format) }
                    # glTF core caps each channel at 1. Preserve the hue even
                    # when the brightest profile reaches its upper limit.
                    $highest = [Math]::Max($rgb[0],[Math]::Max($rgb[1],$rgb[2]))
                    $multiplier = [Math]::Min($Options.Gain / 100.0,1.0 / $highest)
                    $scaled = foreach ($val in $rgb) { ($val * $multiplier).ToString('0.#########',$format) }
                    $tints[$key] = '"emissiveFactor":[' + ($scaled -join ',') + ']'
                }
                [IO.File]::WriteAllText($dest,$contents.Replace($key,$tints[$key]),$encoder)
                $adjusted++
                continue
            }
            [IO.File]::Copy($inputFile,$dest,$false)
            continue
        }
        $contents = [IO.File]::ReadAllText($inputFile)
        if ($kind -ceq 'buildings' -and $Options.Hide.Count -gt 0 -and $g -match '^[0-9]+$') {
            $buf = [Text.StringBuilder]::new($contents.Length)
            $start = 0
            $items = $objects.Matches($contents)
            if ($items.Count -ne [regex]::Matches($contents,'<SceneryObject ').Count) {
                throw "Unrecognized object formatting in $relative"
            }
            foreach ($item in $items) {
                $slot = [Convert]::ToInt32($item.Groups[1].Value,16)
                if ($Options.Hide.ContainsKey($slot)) {
                    $null = $buf.Append($contents,$start,$item.Index-$start)
                    $start = $item.Index+$item.Length
                    $removed++
                }
            }
            if ($start -gt 0) {
                $null = $buf.Append($contents,$start,$contents.Length-$start)
                $contents = $buf.ToString()
            }
        }
        $placed += [regex]::Matches($contents,'<SceneryObject ').Count
        $areas += [regex]::Matches($contents,'<Polygon ').Count
        # A completely empty FSData tile should not be given to fspackagetool.
        if ($contents.Contains('<SceneryObject ') -or $contents.Contains('<Polygon ')) {
            [IO.File]::WriteAllText($dest,$contents,$encoder)
        }
    }
    if (($placed -ne ($Options.Buildings-$removed)) -or ($areas -ne $Options.Masks) -or $sceneFiles -eq 0) {
        throw 'Variant validation failed. Use a fresh extraction of the SDK archive.'
    }
    if ($Options.Gain -ne 100) {
        $models = @($Index.files | Where-Object { $_.path.EndsWith('.gltf') }).Count
        if ($adjusted -ne $models -or $adjusted -eq 0) { throw 'One or more LOD lighting materials were skipped.' }
        Write-Host "Adjusted $adjusted glTF files using $($tints.Count) lighting profiles."
    }
    if ($removed -ne $Options.Hide.Count) {
        if ($Index.variant -ne 'lite') { throw 'One or more requested buildings were not found.' }
        Write-Host ("Already absent in Lite: {0}" -f ($Options.Hide.Count-$removed))
    }
    Write-Host ("Prepared variant | Buildings: {0} | Polygons: {1} | Hidden: {2}" -f $placed,$areas,$removed)
    return $dir
}


function Test-ShanghaiPackage([datetime]$startTime) {
    foreach ($file in @('manifest.json','layout.json')) {
        $path = Join-Path $output $file
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Package output missing: $path" }
        $null = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    $layout = Get-Content -LiteralPath (Join-Path $output 'layout.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $bgls = @($layout.content | Where-Object { $_.path -match '\.bgl$' })
    if ($bgls.Count -lt 2) { throw 'Expected model library and scenery BGLs. Read Build.log for SDK errors.' }
    foreach ($entry in $layout.content) {
        $path = Join-Path $output $entry.path
        if (-not [IO.File]::Exists($path)) { throw "Missing layout file: $path" }
        if ([IO.FileInfo]::new($path).Length -ne [long]$entry.size) { throw "Incomplete layout file: $path" }
    }
    $fresh = 0
    foreach ($entry in $bgls) {
        $path = Join-Path $output $entry.path
        $file = [IO.FileInfo]::new($path)
        if ($file.Length -eq 0) { throw "Empty BGL: $path" }
        if ($file.LastWriteTimeUtc -ge $startTime.AddSeconds(-3)) { $fresh++ }
    }
    if ($fresh -lt 2) { throw 'No fresh BGL set found. Check the simulator installation and Build.log.' }
    Write-Host ("Verified {0} BGL files in the package." -f $bgls.Count)
}

try {
    $index = Test-ShanghaiSources
    $options = Read-ShanghaiOptions -Index $index
    if ($CheckOnly -and $PrepareOnly) { throw 'Choose either -CheckOnly or -PrepareOnly.' }
    if ($CheckOnly) {
        Write-Host 'Source checksums passed. CheckOnly did not run the simulator.'
        exit 0
    }
    if (-not $PrepareOnly) { $exe = Find-ShanghaiPackageTool }
    $projectRoot = New-ShanghaiScene -Index $index -Options $options
    $project = Join-Path $projectRoot 'ShanghaiS20.xml'
    $output = Join-Path (Join-Path $projectRoot 'Packages') $package
    Write-Host "SDK project: $project"
    if ($PrepareOnly) {
        Write-Host 'Ready for DevMode. PrepareOnly did not run the simulator.'
        exit 0
    }
    $arguments = @($project,'-rebuild','-nopause')
    if ($ForceSteam) { $arguments += '-forcesteam' }
    Write-Host "Compiling with $exe"
    Write-Host 'The SDK may launch Flight Simulator 2024. Leave it open until the build finishes.'
    $startTime = [DateTime]::UtcNow
    Set-Content -LiteralPath $log -Value ('Start ' + $startTime.ToString('u')) -Encoding Unicode
    Push-Location -LiteralPath $projectRoot
    try {
        # Native stderr can arrive as ErrorRecord objects in Windows PowerShell.
        $ErrorActionPreference = 'Continue'
        & $exe @arguments 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log
        $code = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = 'Stop'
        Pop-Location
    }
    if ($code -ne 0) { throw "Package Tool exited with code $code. See $log" }
    if (Select-String -LiteralPath $log -Quiet -Pattern '([1-9][0-9]*\s+errors?\b|\bbuild failed\b|\bfailed to build\b|\bfailed to compile\b|\[ERROR\])') {
        throw "The SDK reported build errors. See $log"
    }
    Test-ShanghaiPackage $startTime
    Write-Host 'Built package. Copy this folder into your active MSFS 2024 Community folder:' -ForegroundColor Green
    Write-Host $output
    exit 0
}
catch {
    Write-Host ("ERROR: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
