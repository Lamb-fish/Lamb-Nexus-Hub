#!/bin/sh
# Only OS summaries, public service names, listener ports and project collision checks.
set -u
export LC_ALL=C
echo '== system =='
date -u
uname -srm
[ ! -r /etc/os-release ] || grep -E '^(NAME|VERSION|PRETTY_NAME)=' /etc/os-release
id
printf 'home writable: '; if test -w "$HOME"; then echo yes; else echo no; fi
printf 'CPU available: '; nproc
uptime
free -m
df -hP / "$HOME"
df -iP / "$HOME"
if command -v vmstat >/dev/null; then vmstat 1 3; fi
echo '== listeners =='
ss -H -lntu | awk '{print $1, $5}' | sort -u
echo '== services =='
systemctl list-units --type=service --state=running --no-legend --no-pager 2>/dev/null | awk '{print $1}'
echo '== tools =='
for t in git python3 docker openssl; do command -v "$t" || echo "$t unavailable"; done
python3 --version
python3 -B -c "import importlib.util as f;print({m:bool(f.find_spec(m)) for m in ['cryptography','dotenv','pyotp']})"
if test -e "$HOME/lamb-nexus-hub"; then echo 'project directory already exists'; else echo 'project directory unused'; fi
if command -v docker >/dev/null; then
  docker compose version
  if docker info >/dev/null 2>&1; then
    docker version --format 'Docker server {{.Server.Version}}'
    docker info --format 'CPU {{.NCPU}} memory {{.MemTotal}} containers {{.ContainersRunning}} DockerRootDir {{.DockerRootDir}}'
    docker ps --format '{{.Names}} {{.Status}} {{.Ports}}'
    docker compose ls --format table | awk '{print $1,$2}'
    docker network ls --format '{{.Name}}' | grep '^lnh-' || true
    docker volume ls --format '{{.Name}}' | grep '^lnh-' || true
    docker image ls --format '{{.Repository}}:{{.Tag}}' | grep -E '^(lnh-|postgres:16|nginx:stable|node:24|python:3.13)' || true
    df -hP "$(docker info --format '{{.DockerRootDir}}')" 2>/dev/null || true
  else
    echo 'Docker daemon not accessible to this account. No elevated commands attempted.'
  fi
fi
echo '== read-only inspection complete =='
