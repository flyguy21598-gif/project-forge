"""Static analysis modules: Repository Intelligence, Code Diagnostics, and Security Inspection."""

from forge.analyzers.diagnostics import run_code_diagnostics
from forge.analyzers.repository import analyze_repository
from forge.analyzers.security import run_security_inspection

__all__ = ["analyze_repository", "run_code_diagnostics", "run_security_inspection"]
