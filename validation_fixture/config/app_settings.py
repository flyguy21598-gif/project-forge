"""Settings file with deliberately planted security configuration & credential indicators."""

DEBUG = True
DB_PASSWORD = "fixture_SuperSecret_Password99!"
AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"
CORS_CONFIG = {
    "allow_origins": ["*"],
}
TLS_VERIFY = False
