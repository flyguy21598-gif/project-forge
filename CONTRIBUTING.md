# Contributing to PROJECT FORGE

PROJECT FORGE is 100% free and open-source under the MIT License. Contributions, bug reports, language analyzer extensions, and documentation improvements are welcome.

## Development Setup

```bash
git clone <your-repo-url>
cd project-forge
make install
./run-tests.sh
```

## Contribution Guidelines

1. **Evidence over claims:** Every diagnostic or security rule must produce concrete file/line evidence, a reproduction hint, a suggested fix, and a verification method. Distinguish `confirmed` findings from `static_indicator` heuristics.
2. **Local-first guarantee:** Core functionality must run completely offline with zero paid APIs or cloud dependencies.
3. **Safety first:** Never execute target repository code without explicit user confirmation and timeout enforcement.
4. **Tests required:** Add or update pytest coverage in `tests/` and verify `./run-tests.sh` passes before opening a pull request.

## High-Impact Areas for Contributors

- Full AST diagnostics for TypeScript/JavaScript, Go, and Rust
- Expanded offline CVE advisory datasets (e.g., OSV JSON import command)
- Additional test runner parsers (Vitest/Jest JSON reporters, `cargo test`)
- IDE / pre-commit hook integrations
