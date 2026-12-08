# PowerShell

Verified host version: PowerShell 5.1.26100.9818. For Docker commands, use a PowerShell argument array (`& docker @dockerArgs`) to preserve each argument separately. Avoid nested inline Python quoting; prefer the runtime's test runner directly or a temporary script file.

For `ConvertFrom-Json`, the result is a `PSCustomObject`; test fields with `$item.PSObject.Properties.Name -contains 'field'`, not `.Contains()`. Keep here-string delimiters on standalone lines. Validate outer and embedded scripts with `[System.Management.Automation.Language.Parser]` before use. If host policy blocks a verified local script, do not change persistent policy; any process-only override must be explicitly authorized and documented. Diagnostic parsers must allowlist nested scope names/fields and error categories and count parse/property errors without printing raw lines.
