"""Application module with planted broken imports, missing dependency, injection, subprocess, and error-handling issues."""

import hashlib
import os
import sqlite3
import subprocess
import yaml  # declared in requirements.txt (PyYAML==5.3.1)
import pydantic  # installed in env, NOT declared in requirements.txt -> missing dependency!
import nonexistent_phantom_library_xyz  # broken import!
from .does_not_exist_local import missing_helper  # broken relative import!


def get_user_by_name(conn: sqlite3.Connection, username: str):
    cursor = conn.cursor()
    # Deliberate SQL injection indicator
    cursor.execute(f"SELECT id, username FROM users WHERE username = '{username}'")
    return cursor.fetchall()


def run_admin_diagnostic(user_cmd: str) -> str:
    # Deliberate insecure subprocess shell=True indicator
    out = subprocess.check_output(f"echo {user_cmd}", shell=True, text=True)
    return out


def evaluate_expression(expr: str):
    # Deliberate eval() code injection indicator
    return eval(expr)


def load_untrusted_yaml(raw_yaml: str):
    # Deliberate unsafe yaml.load without SafeLoader
    return yaml.load(raw_yaml)


def read_uploaded_file(user_filename: str) -> str:
    # Deliberate path traversal + unclosed open() indicator
    f = open(os.path.join("/var/data/uploads", user_filename), "r", encoding="utf-8")
    data = f.read()
    f.close()
    return data


def hash_user_password(password: str) -> str:
    # Deliberate weak MD5 password hashing indicator
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def parse_with_bare_except(raw: str) -> int:
    try:
        return int(raw)
    except:
        return -1


def validate_model_name() -> str:
    return pydantic.__name__
