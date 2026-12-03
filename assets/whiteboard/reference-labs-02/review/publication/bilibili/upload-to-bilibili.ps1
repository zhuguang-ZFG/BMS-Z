param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Validate', 'Login', 'ListSeasons', 'Publish')]
    [string]$Action,

    [string]$SectionId,
    [string]$Bvid,
    [string]$CoverUrl,
    [string]$CookieFile = (Join-Path $env:LOCALAPPDATA 'biliup\cookies.json')
)

$ErrorActionPreference = 'Stop'
$packageDir = $PSScriptRoot
$metadataPath = Join-Path $packageDir 'submission.json'
$metadata = Get-Content -LiteralPath $metadataPath -Raw -Encoding utf8 | ConvertFrom-Json
$videoPath = Join-Path $packageDir $metadata.video_file

function Test-SubmissionPackage {
    $reviewDir = [IO.Path]::GetFullPath((Join-Path $packageDir '../../polish'))
    $receiptPath = Join-Path $reviewDir 'workflow-validation.json'
    $receipt = Get-Content -LiteralPath $receiptPath -Raw -Encoding utf8 | ConvertFrom-Json
    if ($receipt.status -ne 'passed' -or
        (Get-FileHash -LiteralPath $receiptPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $metadata.review_receipt_sha256) {
        throw 'Package does not match the latest passed review. Rebuild with tools/prepare_whiteboard_bilibili_02.py.'
    }
    foreach ($artifact in $receipt.artifacts.PSObject.Properties) {
        $path = Join-Path $reviewDir $artifact.Name
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $artifact.Value) {
            throw "Review artifact changed: $($artifact.Name)"
        }
    }
    foreach ($item in @(
        @{File=$metadata.video_file; Hash=$metadata.video_sha256},
        @{File=$metadata.cover; Hash=$metadata.cover_sha256},
        @{File=$metadata.subtitle_file; Hash=$metadata.subtitle_sha256}
    )) {
        $path = Join-Path $packageDir $item.File
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $item.Hash) {
            throw "Submission file changed: $($item.File)"
        }
    }
    if ($receipt.artifacts.($metadata.video_file) -ne $metadata.video_sha256 -or
        (Get-FileHash -LiteralPath (Join-Path $reviewDir $metadata.subtitle_file) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $metadata.subtitle_sha256) {
        throw 'Submission video or subtitles differ from the approved review.'
    }
    Write-Host 'PASS: current approved video, subtitle, cover, and review receipt.'
}

function Invoke-Biliup {
    param([string[]]$BiliupArgs)
    $npmArgs = @('exec', '--yes', '--package=@biliup/cli@1.3.6', '--', 'biliup', '-u', $CookieFile) + $BiliupArgs
    & npm.cmd @npmArgs
    if ($LASTEXITCODE -ne 0) {
        throw "biliup failed with exit code $LASTEXITCODE"
    }
}

switch ($Action) {
    'Validate' {
        Test-SubmissionPackage
    }
    'Login' {
        $cookieDir = Split-Path -Parent $CookieFile
        New-Item -ItemType Directory -Force -Path $cookieDir | Out-Null
        Invoke-Biliup @('login')
        if (-not (Test-Path -LiteralPath $CookieFile)) {
            throw "Login finished but cookie file was not created: $CookieFile"
        }
        Write-Host 'Login information is stored locally. Do not share the cookie file.'
    }

    'ListSeasons' {
        if (-not (Test-Path -LiteralPath $CookieFile)) {
            throw "No login file found. Run this script with -Action Login first."
        }
        Invoke-Biliup @('season', 'list', '--json')
    }

    'Publish' {
        Test-SubmissionPackage
        if ($Bvid -and $Bvid -notmatch '^BV[0-9A-Za-z]{10}$') {
            throw 'Invalid BV ID; nothing was uploaded.'
        }
        if (-not (Test-Path -LiteralPath $CookieFile)) {
            $cookieDir = Split-Path -Parent $CookieFile
            New-Item -ItemType Directory -Force -Path $cookieDir | Out-Null
            Write-Host 'No local Bilibili login found. Starting the QR login flow; scan it with the account that should own this submission.'
            Invoke-Biliup @('login')
            if (-not (Test-Path -LiteralPath $CookieFile)) {
                throw "Login did not create the local cookie file: $CookieFile"
            }
        }
        if ([string]::IsNullOrWhiteSpace($SectionId)) {
            Write-Host 'Your collections and sections:'
            Invoke-Biliup @('season', 'list', '--json')
            $SectionId = Read-Host 'Enter the target section ID. The video will not upload until you provide it'
        }
        if ([string]::IsNullOrWhiteSpace($SectionId)) {
            throw 'No collection section ID supplied; nothing was uploaded.'
        }
        if ($SectionId -notmatch '^\d+$') {
            throw 'Collection section ID must contain digits only.'
        }
        if ($Bvid) {
            Invoke-Biliup @('season', 'add', $SectionId, '--vid', $Bvid)
            @{bvid=$Bvid; section_id=$SectionId; video_sha256=$metadata.video_sha256; collection_added=$true} |
                ConvertTo-Json | Set-Content -LiteralPath (Join-Path $packageDir 'upload-result.json') -Encoding utf8
            Write-Host "Existing submission $Bvid added to section $SectionId; no upload was performed."
            return
        }
        $uploadReceipt = Join-Path $packageDir 'upload-result.json'
        if (Test-Path -LiteralPath $uploadReceipt) {
            throw 'A previous upload receipt exists. Inspect it and resume using -Bvid instead of uploading again.'
        }
        if (-not (Test-Path -LiteralPath $videoPath)) {
            throw "Video file not found: $videoPath"
        }

        $actualVideoHash = (Get-FileHash -LiteralPath $videoPath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualVideoHash -ne $metadata.video_sha256.ToLowerInvariant()) {
            throw 'Video hash differs from submission.json; refusing to upload an unverified file.'
        }

        $uploadArgs = @(
            'upload', $videoPath, '--submit', 'web', '--copyright', '1', '--tid', '201',
            '--title', [string]$metadata.title,
            '--desc', [string]$metadata.description,
            '--tag', ([string]::Join(',', [string[]]$metadata.tags))
        )
        if (-not [string]::IsNullOrWhiteSpace($CoverUrl)) {
            $uploadArgs += @('--cover', $CoverUrl)
        } else {
            $coverPath = Join-Path $packageDir $metadata.cover
            if (-not (Test-Path -LiteralPath $coverPath)) {
                throw "Cover file not found: $coverPath"
            }
            $actualCoverHash = (Get-FileHash -LiteralPath $coverPath -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($actualCoverHash -ne $metadata.cover_sha256.ToLowerInvariant()) {
                throw 'Cover hash differs from submission.json; refusing to upload an unverified cover.'
            }
            $uploadArgs += @('--cover', $coverPath)
        }
        $uploadOutput = @(Invoke-Biliup $uploadArgs 2>&1 | ForEach-Object { "$($_)" })
        $uploadText = $uploadOutput -join "`n"
        $uploadText | Write-Host
        if ($LASTEXITCODE -ne 0) {
            throw 'Upload did not complete successfully. Check the output above before retrying to avoid duplicate submissions.'
        }

        if ([string]::IsNullOrWhiteSpace($Bvid)) {
            $bvidMatch = [regex]::Match($uploadText, 'BV[0-9A-Za-z]{10}')
            if ($bvidMatch.Success) {
                $Bvid = $bvidMatch.Value
            } else {
                $Bvid = Read-Host 'Upload finished. Enter the new BV ID shown by biliup (do not rerun upload)'
            }
        }
        if ($Bvid -notmatch '^BV[0-9A-Za-z]{10}$') {
            throw "Invalid BV ID '$Bvid'. The video may already be uploaded; verify it before retrying."
        }
        Write-Host "Uploaded video: $Bvid. Adding it to section $SectionId ..."
        @{bvid=$Bvid; section_id=$SectionId; video_sha256=$metadata.video_sha256; collection_added=$false} |
            ConvertTo-Json | Set-Content -LiteralPath $uploadReceipt -Encoding utf8
        Invoke-Biliup @('season', 'add', $SectionId, '--vid', $Bvid)
        @{bvid=$Bvid; section_id=$SectionId; video_sha256=$metadata.video_sha256; collection_added=$true} |
            ConvertTo-Json | Set-Content -LiteralPath $uploadReceipt -Encoding utf8
    }
}
