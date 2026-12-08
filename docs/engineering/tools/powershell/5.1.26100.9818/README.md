# PowerShell 5.1.26100.9818

Verified host shell on 2026-12-04. Use an explicit argument array and `& docker @dockerArgs`; capture process output and emit allowlisted parsed fields only. Keep Docker diagnostics sanitized. Avoid nested inline Python quoting.

For Docker checks, capture `$LASTEXITCODE` immediately after `& docker @dockerArgs`, before filtering output. `$Host` is a read-only automatic variable; name digest variables `$hostHash`. A mounted-source SHA-256 check succeeded with the image's `sha256sum` entrypoint after the inline Python invocation failed. Parse JSON with `ConvertFrom-Json -ErrorAction Stop`; count parse errors and verify each exposed counter is a non-negative integer. The bounded Devpost probe returned valid JSON with zero parse or counter errors.

### Interactive execution and native stderr - 2026-12-06

Observed environment: Windows PowerShell 5.1.

Native tools can emit informational warnings through stderr.
With ErrorActionPreference=Stop, PowerShell can interrupt
diagnostic execution before native exit-code evaluation.

Use ErrorActionPreference=Continue for controlled native-command
diagnostics, capture output, and evaluate LASTEXITCODE immediately.

Do not treat stderr alone as proof of native-command failure.
Do not ignore nonzero native exit codes.

For interactive multi-statement scripts, use a complete
script block invoked with the call operator.

Keep the closing brace and else keyword together when submitting
interactive conditional blocks to avoid incomplete parsing.

Sanitize captured diagnostics before displaying or documenting
them. Preserve underlying configuration and runtime values.

Git LF-to-CRLF warnings are not themselves diff-check failures.
Do not change repository-wide line-ending configuration solely
to suppress such warnings.
