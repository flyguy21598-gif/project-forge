"""Deliberate failing import test to verify import_error categorization."""


def test_broken_import_failure():
    import definitely_nonexistent_module_for_forge_validation  # noqa: F401
    assert True
