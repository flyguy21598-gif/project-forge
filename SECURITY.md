# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 1.0.x | Yes |

## Reporting a Vulnerability

If you discover a security vulnerability in PROJECT FORGE itself (for example, in subprocess argument handling, filesystem browsing path validation, or secret redaction), please report it responsibly via GitHub Security Advisories:

- Open a private advisory at: `https://github.com/flyguy21598-gif/project-forge/security/advisories/new`
- Or open an issue for non-sensitive static analyzer false positives/negatives.

## Security Design Guarantees

- Static inspection never executes target repository code.
- Test execution is strictly disabled by default and requires explicit user confirmation (`user_confirmed_test_execution=true` / `--confirm-test-execution`) before running a timeout-enforced subprocess (`shell=False`).
- Detected secrets and API keys are redacted before storage or report output.
