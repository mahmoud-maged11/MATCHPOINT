$ErrorActionPreference = 'Stop'

$wrapperPath = Join-Path $PSScriptRoot '..\tools\powerbi_phase4_dry_run.ps1'
. $wrapperPath -DefineOnly

$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('matchpoint-phase4-path-tests-' + [guid]::NewGuid().ToString('N'))
$verified = @()
$notVerified = @()
$failures = @()
$knownLinkPaths = @()

function Add-Verified {
  param([string]$ReasonCode)
  $script:verified += $ReasonCode
}

function Add-NotVerified {
  param([string]$ReasonCode)
  $script:notVerified += $ReasonCode
}

function Assert-ExpectedFailure {
  param(
    [scriptblock]$Action,
    [string]$ExpectedReasonCode
  )
  try {
    & $Action
    $script:failures += 'expected_failure_missing'
  }
  catch {
    if ($_.Exception.Message -eq $ExpectedReasonCode) {
      Add-Verified -ReasonCode $ExpectedReasonCode
    }
    else {
      $script:failures += 'unexpected_reason_code'
    }
  }
}

function Try-NewLink {
  param(
    [string]$LinkPath,
    [string]$TargetPath,
    [ValidateSet('Junction', 'SymbolicLink')]
    [string]$ItemType
  )
  try {
    $null = New-Item -ItemType $ItemType -Path $LinkPath -Target $TargetPath -Force -ErrorAction Stop
    $script:knownLinkPaths += $LinkPath
    return $true
  }
  catch {
    return $false
  }
}

function Remove-OwnedTestTree {
  param([string]$Root)
  $cleanupSafe = $true
  foreach ($linkPath in @($knownLinkPaths)) {
    if (-not (Test-Path -LiteralPath $linkPath)) {
      continue
    }
    try {
      $item = Get-Item -LiteralPath $linkPath -Force -ErrorAction Stop
      if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -eq 0) {
        $cleanupSafe = $false
        continue
      }
      if ($item.PSIsContainer) {
        [System.IO.Directory]::Delete($linkPath, $false)
      }
      else {
        [System.IO.File]::Delete($linkPath)
      }
    }
    catch {
      $cleanupSafe = $false
    }
  }
  foreach ($linkPath in @($knownLinkPaths)) {
    if (Test-Path -LiteralPath $linkPath) {
      $cleanupSafe = $false
    }
  }
  if ($cleanupSafe -and (Test-Path -LiteralPath $Root)) {
    Remove-Item -LiteralPath $Root -Recurse -Force -ErrorAction Stop
  }
  return $cleanupSafe
}

try {
  $null = New-Item -ItemType Directory -Path $tempRoot -Force

  $traversalRoot = Join-Path $tempRoot 'traversal-root'
  $null = New-Item -ItemType Directory -Path $traversalRoot -Force
  Assert-ExpectedFailure -ExpectedReasonCode 'binding_path_out_of_root' -Action {
    Resolve-ValidatedBindingPath -RepoRoot $traversalRoot -ModelRoot $traversalRoot -Path '../outside.tmdl' -ExpectedPath 'inside.tmdl'
  }

  $validRoot = Join-Path $tempRoot 'valid-root'
  $validNested = Join-Path $validRoot 'nested'
  $null = New-Item -ItemType Directory -Path $validNested -Force
  $validFile = Join-Path $validNested 'model.tmdl'
  Set-Content -LiteralPath $validFile -Value 'synthetic' -Encoding UTF8
  $resolvedValid = Resolve-ValidatedBindingPath -RepoRoot $tempRoot -ModelRoot $validRoot -Path 'valid-root/nested/model.tmdl' -ExpectedPath 'valid-root/nested/model.tmdl'
  if ($resolvedValid -eq [System.IO.Path]::GetFullPath($validFile)) {
    Add-Verified -ReasonCode 'valid_nested_regular_path'
  }
  else {
    $failures += 'valid_regular_path_mismatch'
  }

  $fileRoot = Join-Path $tempRoot 'file-reparse-root'
  $outsideFile = Join-Path $tempRoot 'outside.tmdl'
  $null = New-Item -ItemType Directory -Path $fileRoot -Force
  Set-Content -LiteralPath $outsideFile -Value 'synthetic' -Encoding UTF8
  $fileLink = Join-Path $fileRoot 'linked.tmdl'
  if (Try-NewLink -LinkPath $fileLink -TargetPath $outsideFile -ItemType SymbolicLink) {
    Assert-ExpectedFailure -ExpectedReasonCode 'semantic_model_reparse_point_present' -Action {
      Get-ModelInventory -Root $fileRoot
    }
  }
  else {
    Add-NotVerified -ReasonCode 'file_symlink_creation_unavailable'
  }

  $nestedRoot = Join-Path $tempRoot 'nested-reparse-root'
  $nestedTarget = Join-Path $tempRoot 'nested-target'
  $null = New-Item -ItemType Directory -Path $nestedRoot -Force
  $null = New-Item -ItemType Directory -Path $nestedTarget -Force
  Set-Content -LiteralPath (Join-Path $nestedTarget 'nested.tmdl') -Value 'synthetic' -Encoding UTF8
  $nestedSymlink = Join-Path $nestedRoot 'linked-directory-symlink'
  if (Try-NewLink -LinkPath $nestedSymlink -TargetPath $nestedTarget -ItemType SymbolicLink) {
    Assert-ExpectedFailure -ExpectedReasonCode 'semantic_model_reparse_point_present' -Action {
      Get-ModelInventory -Root $nestedRoot
    }
  }
  else {
    Add-NotVerified -ReasonCode 'nested_directory_link_creation_unavailable'
  }

  $junctionRoot = Join-Path $tempRoot 'junction-root'
  $junctionTarget = Join-Path $tempRoot 'junction-target'
  $null = New-Item -ItemType Directory -Path $junctionRoot -Force
  $null = New-Item -ItemType Directory -Path $junctionTarget -Force
  Set-Content -LiteralPath (Join-Path $junctionTarget 'junction.tmdl') -Value 'synthetic' -Encoding UTF8
  $junctionLink = Join-Path $junctionRoot 'linked-directory-junction'
  if (Try-NewLink -LinkPath $junctionLink -TargetPath $junctionTarget -ItemType Junction) {
    Assert-ExpectedFailure -ExpectedReasonCode 'semantic_model_reparse_point_present' -Action {
      Get-ModelInventory -Root $junctionRoot
    }
  }
  else {
    Add-NotVerified -ReasonCode 'junction_creation_unavailable'
  }

  $ancestorTarget = Join-Path $tempRoot 'ancestor-target'
  $ancestorLink = Join-Path $tempRoot 'ancestor-link'
  $null = New-Item -ItemType Directory -Path $ancestorTarget -Force
  $ancestorModel = Join-Path $ancestorTarget 'model'
  $null = New-Item -ItemType Directory -Path $ancestorModel -Force
  Set-Content -LiteralPath (Join-Path $ancestorModel 'model.tmdl') -Value 'synthetic' -Encoding UTF8
  if (Try-NewLink -LinkPath $ancestorLink -TargetPath $ancestorTarget -ItemType Junction) {
    $modelThroughAncestor = Join-Path $ancestorLink 'model'
    Assert-ExpectedFailure -ExpectedReasonCode 'semantic_model_root_reparse_point' -Action {
      Get-ModelInventory -Root $modelThroughAncestor
    }
  }
  else {
    Add-NotVerified -ReasonCode 'ancestor_junction_creation_unavailable'
  }
}
catch {
  $failures += 'path_regression_harness_failed'
}
finally {
  if (Test-Path -LiteralPath $tempRoot) {
    if (-not (Remove-OwnedTestTree -Root $tempRoot)) {
      $failures += 'owned_temp_cleanup_not_verified'
    }
  }
}

$status = if ($failures.Count -eq 0 -and $notVerified.Count -eq 0) { 'VERIFIED_NEGATIVE_CASES' } else { 'NOT_VERIFIED' }
$reason = if ($failures.Count -ne 0) { 'path_regression_failure' } elseif ($notVerified.Count -ne 0) { 'link_creation_unavailable' } else { 'reparse_and_traversal_rejected' }
[ordered]@{
  verification_status = $status
  reason_code = $reason
  verified_case_count = $verified.Count
  not_verified_case_count = $notVerified.Count
  failure_count = $failures.Count
} | ConvertTo-Json -Compress

if ($status -ne 'VERIFIED_NEGATIVE_CASES') {
  exit 1
}
exit 0
