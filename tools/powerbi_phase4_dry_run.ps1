param([switch]$DefineOnly)

$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$modelRoot = Join-Path $repoRoot 'analytics\powerbi\MATCHPOINT_Market_Intelligence.SemanticModel'
$pythonPath = 'C:\Users\Zalot\AppData\Local\Programs\Python\Python312\python.exe'
$transformerPath = Join-Path $repoRoot 'tools\powerbi_phase4_release_binding.py'
$processTimeoutMilliseconds = 60000
$streamTimeoutMilliseconds = 10000

$expectedMapping = [ordered]@{
  'vw_active_release_info' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_active_release_info.tmdl'
  'vw_bridge_opportunity_categories' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_bridge_opportunity_categories.tmdl'
  'vw_bridge_opportunity_employment_types' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_bridge_opportunity_employment_types.tmdl'
  'vw_bridge_opportunity_skills' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_bridge_opportunity_skills.tmdl'
  'vw_bridge_opportunity_work_modes' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_bridge_opportunity_work_modes.tmdl'
  'vw_dim_categories' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_dim_categories.tmdl'
  'vw_dim_dates_standard' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_dim_dates_standard.tmdl'
  'vw_dim_locations_active' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_dim_locations_active.tmdl'
  'vw_dim_organizations_active' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_dim_organizations_active.tmdl'
  'vw_dim_skills' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_dim_skills.tmdl'
  'vw_dim_sources' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_dim_sources.tmdl'
  'vw_fct_collection_runs' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_fct_collection_runs.tmdl'
  'vw_fct_opportunities' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_fct_opportunities.tmdl'
  'vw_fct_opportunity_sources' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_fct_opportunity_sources.tmdl'
  'vw_kpi_executive_summary' = 'analytics/powerbi/MATCHPOINT_Market_Intelligence.SemanticModel/definition/tables/vw_kpi_executive_summary.tmdl'
}

$verificationStatus = 'NOT_VERIFIED'
$reasonCode = 'wrapper_not_completed'
$nativeExitCode = $null
$nativeStderrPresent = $null
$nativeTimedOut = $null
$structuredOutputValid = $false
$beforeAvailable = $false
$afterAvailable = $false
$comparisonPerformed = $false
$fingerprintsEqual = $null
$beforeCount = $null
$afterCount = $null
$changedCount = $null
$actualBindingCount = $null
$distinctBindingCount = $null
$missingBindingCount = $null
$duplicateBindingCount = $null
$unexpectedBindingCount = $null
$before = $null
$after = $null
$comparison = $null
$processResult = $null

function Assert-NoReparsePointPath {
  param(
    [string]$Path,
    [string]$ReasonCode
  )
  $current = [System.IO.Path]::GetFullPath($Path)
  while ($true) {
    $item = Get-Item -LiteralPath $current -Force -ErrorAction Stop
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
      throw $ReasonCode
    }
    $parent = [System.IO.Directory]::GetParent($current)
    if ($null -eq $parent -or $parent.FullName -eq $current) {
      break
    }
    $current = $parent.FullName
  }
}

function Get-ModelInventory {
  param([string]$Root)

  $rootFull = ([System.IO.Path]::GetFullPath($Root)).TrimEnd('\')
  if (-not (Test-Path -LiteralPath $rootFull -PathType Container)) {
    throw 'semantic_model_root_missing'
  }
  Assert-NoReparsePointPath -Path $rootFull -ReasonCode 'semantic_model_root_reparse_point'
  $entries = @(Get-ChildItem -LiteralPath $rootFull -Recurse -Force -ErrorAction Stop)
  foreach ($entry in $entries) {
    if (($entry.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
      throw 'semantic_model_reparse_point_present'
    }
  }
  $files = @($entries | Where-Object { -not $_.PSIsContainer })
  if ($files.Count -eq 0) {
    throw 'semantic_model_inventory_empty'
  }
  $inventory = @{}
  foreach ($file in $files) {
    $fullPath = [System.IO.Path]::GetFullPath($file.FullName)
    $rootPrefix = $rootFull + '\'
    if (-not $fullPath.StartsWith($rootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
      throw 'semantic_model_file_out_of_root'
    }
    $relative = $fullPath.Substring($rootPrefix.Length).Replace('\', '/')
    if ([string]::IsNullOrWhiteSpace($relative) -or $inventory.ContainsKey($relative)) {
      throw 'semantic_model_inventory_invalid'
    }
    $hash = (Get-FileHash -LiteralPath $fullPath -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
    if ([string]::IsNullOrWhiteSpace($hash)) {
      throw 'semantic_model_fingerprint_missing'
    }
    $inventory[$relative] = $hash
  }
  return $inventory
}

function Compare-ModelInventories {
  param(
    [hashtable]$Before,
    [hashtable]$After
  )

  $allPaths = @{}
  foreach ($relative in @($Before.Keys)) {
    $allPaths[$relative] = $true
  }
  foreach ($relative in @($After.Keys)) {
    $allPaths[$relative] = $true
  }
  $changed = 0
  foreach ($relative in @($allPaths.Keys)) {
    $beforePresent = $Before.ContainsKey($relative)
    $afterPresent = $After.ContainsKey($relative)
    if (-not $beforePresent -or -not $afterPresent -or $Before[$relative] -ne $After[$relative]) {
      $changed++
    }
  }
  [pscustomobject]@{
    equal = ($changed -eq 0)
    before_count = $Before.Count
    after_count = $After.Count
    changed_count = $changed
  }
}

function Quote-NativeArgument {
  param([string]$Value)
  if ($Value.IndexOf([char]34) -ge 0) {
    throw 'native_argument_quoting_unsupported'
  }
  return [char]34 + $Value + [char]34
}

function Stop-ScopedProcess {
  param([System.Diagnostics.Process]$Process)
  if ($null -ne $Process) {
    try {
      if (-not $Process.HasExited) {
        $Process.Kill()
      }
    }
    catch {
    }
  }
}

function Invoke-TransformerDryRun {
  $startInfo = New-Object System.Diagnostics.ProcessStartInfo
  $startInfo.FileName = $pythonPath
  $startInfo.Arguments = Quote-NativeArgument -Value $transformerPath
  $startInfo.WorkingDirectory = $repoRoot
  $startInfo.UseShellExecute = $false
  $startInfo.CreateNoWindow = $true
  $startInfo.RedirectStandardOutput = $true
  $startInfo.RedirectStandardError = $true
  $process = New-Object System.Diagnostics.Process
  $process.StartInfo = $startInfo
  $stdoutTask = $null
  $stderrTask = $null
  try {
    if (-not $process.Start()) {
      return [pscustomobject]@{ exit_code = $null; stdout = ''; stderr_present = $false; timed_out = $false; reason_code = 'native_process_start_failed' }
    }
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    if (-not $process.WaitForExit($processTimeoutMilliseconds)) {
      Stop-ScopedProcess -Process $process
      return [pscustomobject]@{ exit_code = $null; stdout = ''; stderr_present = $false; timed_out = $true; reason_code = 'native_process_timeout' }
    }
    $stdoutCompleted = $stdoutTask.Wait($streamTimeoutMilliseconds)
    $stderrCompleted = $stderrTask.Wait($streamTimeoutMilliseconds)
    if (-not $stdoutCompleted -or -not $stderrCompleted) {
      Stop-ScopedProcess -Process $process
      return [pscustomobject]@{ exit_code = $null; stdout = ''; stderr_present = $false; timed_out = $true; reason_code = 'native_stream_timeout' }
    }
    $stderr = $stderrTask.GetAwaiter().GetResult()
    return [pscustomobject]@{
      exit_code = $process.ExitCode
      stdout = $stdoutTask.GetAwaiter().GetResult()
      stderr_present = -not [string]::IsNullOrWhiteSpace($stderr)
      timed_out = $false
      reason_code = 'native_process_completed'
    }
  }
  catch {
    Stop-ScopedProcess -Process $process
    return [pscustomobject]@{ exit_code = $null; stdout = ''; stderr_present = $false; timed_out = $false; reason_code = 'native_process_invocation_failed' }
  }
  finally {
    $process.Dispose()
  }
}

function Test-JsonIntegerOne {
  param([object]$Value)
  if ($null -eq $Value -or $Value -is [bool]) {
    return $false
  }
  $numeric = $Value -is [byte] -or $Value -is [sbyte] -or $Value -is [int16] -or $Value -is [uint16] -or $Value -is [int32] -or $Value -is [uint32] -or $Value -is [int64] -or $Value -is [uint64] -or $Value -is [single] -or $Value -is [double] -or $Value -is [decimal]
  if (-not $numeric) {
    return $false
  }
  return ([double]$Value -eq 1.0)
}

function Resolve-ValidatedBindingPath {
  param(
    [string]$RepoRoot,
    [string]$ModelRoot,
    [string]$Path,
    [string]$ExpectedPath
  )
  $normalized = $Path.Replace('\', '/')
  if ([string]::IsNullOrWhiteSpace($normalized) -or $normalized.Trim() -ne $normalized) {
    throw 'binding_identity_or_path_invalid'
  }
  if ($normalized.StartsWith('/') -or $normalized.Contains('..') -or $normalized.Contains(':')) {
    throw 'binding_path_out_of_root'
  }
  if ($normalized -ne $ExpectedPath) {
    throw 'binding_partition_mapping_invalid'
  }
  $candidate = [System.IO.Path]::GetFullPath((Join-Path $RepoRoot ($normalized.Replace('/', '\'))))
  $modelRootFull = ([System.IO.Path]::GetFullPath($ModelRoot)).TrimEnd('\') + '\'
  if (-not $candidate.StartsWith($modelRootFull, [System.StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
    throw 'binding_partition_path_invalid'
  }
  Assert-NoReparsePointPath -Path $candidate -ReasonCode 'binding_partition_reparse_point'
  return $candidate
}

if ($DefineOnly) {
  return
}

try {
  $before = Get-ModelInventory -Root $modelRoot
  $beforeAvailable = $true
  $beforeCount = $before.Count
  try {
    $processResult = Invoke-TransformerDryRun
  }
  finally {
    try {
      $after = Get-ModelInventory -Root $modelRoot
      $afterAvailable = $true
      $afterCount = $after.Count
    }
    catch {
      $reasonCode = 'semantic_model_after_inventory_unavailable'
    }
  }

  if ($afterAvailable) {
    $comparison = Compare-ModelInventories -Before $before -After $after
    $comparisonPerformed = $true
    $fingerprintsEqual = [bool]$comparison.equal
    $changedCount = [int]$comparison.changed_count
    if (-not $comparison.equal) {
      $reasonCode = 'semantic_model_fingerprint_changed'
      throw 'semantic_model_fingerprint_changed'
    }
  }
  else {
    throw 'semantic_model_after_inventory_unavailable'
  }

  $nativeExitCode = $processResult.exit_code
  $nativeStderrPresent = [bool]$processResult.stderr_present
  $nativeTimedOut = [bool]$processResult.timed_out
  if ($processResult.reason_code -ne 'native_process_completed' -or $nativeTimedOut) {
    $reasonCode = [string]$processResult.reason_code
    throw 'native_process_failed'
  }
  if ($nativeExitCode -ne 0) {
    $reasonCode = 'dry_run_failed'
    throw 'dry_run_failed'
  }
  if ($nativeStderrPresent) {
    $reasonCode = 'native_stderr_present'
    throw 'native_stderr_present'
  }
  if ([string]::IsNullOrWhiteSpace([string]$processResult.stdout)) {
    $reasonCode = 'structured_output_missing'
    throw 'structured_output_missing'
  }

  try {
    $structured = ConvertFrom-Json -InputObject $processResult.stdout -ErrorAction Stop
  }
  catch {
    $reasonCode = 'structured_output_invalid'
    throw 'structured_output_invalid'
  }
  $records = @($structured)
  $allowedFields = @('path', 'table_identifier', 'transformation_status', 'replacement_count', 'validation_result', 'reason_code')
  $validatedIdentifiers = New-Object System.Collections.Generic.List[string]
  $seenIdentifiers = @{}
  $seenPaths = @{}
  foreach ($record in $records) {
    if ($null -eq $record -or $record -isnot [pscustomobject]) {
      $reasonCode = 'binding_record_type_invalid'
      throw 'binding_record_type_invalid'
    }
    $recordFields = @($record.PSObject.Properties.Name)
    foreach ($field in $recordFields) {
      if (-not ($allowedFields -contains $field)) {
        $reasonCode = 'binding_record_field_invalid'
        throw 'binding_record_field_invalid'
      }
    }
    if ($recordFields.Count -ne $allowedFields.Count) {
      $reasonCode = 'binding_record_schema_incomplete'
      throw 'binding_record_schema_incomplete'
    }
    if ($record.table_identifier -isnot [string] -or $record.path -isnot [string] -or $record.transformation_status -isnot [string] -or $record.validation_result -isnot [string] -or $record.reason_code -isnot [string]) {
      $reasonCode = 'binding_record_field_type_invalid'
      throw 'binding_record_field_type_invalid'
    }
    if (-not (Test-JsonIntegerOne -Value $record.replacement_count)) {
      $reasonCode = 'binding_replacement_count_invalid'
      throw 'binding_replacement_count_invalid'
    }
    $identifier = $record.table_identifier
    $path = $record.path.Replace('\', '/')
    if ([string]::IsNullOrWhiteSpace($identifier) -or [string]::IsNullOrWhiteSpace($path) -or $identifier.Trim() -ne $identifier -or $path.Trim() -ne $path) {
      $reasonCode = 'binding_identity_or_path_invalid'
      throw 'binding_identity_or_path_invalid'
    }
    if (-not $expectedMapping.Contains($identifier) -or $expectedMapping[$identifier] -ne $path) {
      $reasonCode = 'binding_partition_mapping_invalid'
      throw 'binding_partition_mapping_invalid'
    }
    $candidate = Resolve-ValidatedBindingPath -RepoRoot $repoRoot -ModelRoot $modelRoot -Path $path -ExpectedPath $expectedMapping[$identifier]
    if ($seenIdentifiers.ContainsKey($identifier)) {
      $reasonCode = 'binding_identity_duplicated'
      throw 'binding_identity_duplicated'
    }
    if ($seenPaths.ContainsKey($path)) {
      $reasonCode = 'binding_path_duplicated'
      throw 'binding_path_duplicated'
    }
    if ($record.transformation_status -ne 'planned' -or $record.validation_result -ne 'planned' -or $record.reason_code -ne 'complete_expression_validated') {
      $reasonCode = 'binding_validation_metadata_invalid'
      throw 'binding_validation_metadata_invalid'
    }
    $seenIdentifiers[$identifier] = $true
    $seenPaths[$path] = $true
    [void]$validatedIdentifiers.Add($identifier)
  }

  $missing = 0
  foreach ($expected in @($expectedMapping.Keys)) {
    if (-not $seenIdentifiers.ContainsKey($expected)) {
      $missing++
    }
  }
  $unexpected = 0
  foreach ($actual in @($seenIdentifiers.Keys)) {
    if (-not $expectedMapping.Contains($actual)) {
      $unexpected++
    }
  }
  $actualBindingCount = $validatedIdentifiers.Count
  $distinctBindingCount = $seenIdentifiers.Count
  $missingBindingCount = $missing
  $duplicateBindingCount = $records.Count - $seenIdentifiers.Count
  $unexpectedBindingCount = $unexpected
  if ($actualBindingCount -ne $expectedMapping.Count -or $actualBindingCount -ne 15 -or $distinctBindingCount -ne 15 -or $records.Count -ne $actualBindingCount -or $missing -ne 0 -or $unexpected -ne 0 -or $duplicateBindingCount -ne 0) {
    $reasonCode = 'validated_binding_set_invalid'
    throw 'validated_binding_set_invalid'
  }
  $structuredOutputValid = $true
  $verificationStatus = 'VERIFIED_STATIC_DRY_RUN'
  $reasonCode = 'dry_run_verified_no_semantic_model_changes'
  $script:wrapperExitCode = 0
}
catch {
  if ($reasonCode -eq 'wrapper_not_completed') {
    $reasonCode = 'dry_run_wrapper_failed_closed'
  }
}

$result = [ordered]@{
  verification_status = $verificationStatus
  reason_code = $reasonCode
  native_exit_code = $nativeExitCode
  native_stderr_present = $nativeStderrPresent
  native_timed_out = $nativeTimedOut
  structured_output_valid = $structuredOutputValid
  actual_binding_count = $actualBindingCount
  expected_binding_count = $expectedMapping.Count
  distinct_binding_count = $distinctBindingCount
  missing_binding_count = $missingBindingCount
  duplicate_binding_count = $duplicateBindingCount
  unexpected_binding_count = $unexpectedBindingCount
  semantic_model_inventory_before_available = $beforeAvailable
  semantic_model_inventory_after_available = $afterAvailable
  semantic_model_inventory_comparison_performed = $comparisonPerformed
  semantic_model_file_count_before = $beforeCount
  semantic_model_file_count_after = $afterCount
  semantic_model_fingerprint_equal = $fingerprintsEqual
  semantic_model_changed_file_count = $changedCount
}
$result | ConvertTo-Json -Compress
exit $script:wrapperExitCode
