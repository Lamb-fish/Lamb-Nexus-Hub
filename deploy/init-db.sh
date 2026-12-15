#!/bin/sh
set -eu
export HUB_APP_PASSWORD="$(cat /run/secrets/db_app)"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv app_password HUB_APP_PASSWORD
CREATE ROLE hub_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
CREATE DATABASE lambhub OWNER hub_app;
REVOKE ALL ON DATABASE lambhub FROM PUBLIC;
SQL
unset HUB_APP_PASSWORD
