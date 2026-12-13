#!/usr/bin/env bash
# Switch the Next.js frontend on or off beside the web2py site, which is not touched either way.
#
#   scripts/next_frontend.sh on        build and start it; it answers at new.hypatiacatalog.com
#   scripts/next_frontend.sh off       stop and remove it; new.hypatiacatalog.com sends visitors to the main site
#   scripts/next_frontend.sh status    say what .env asks for and whether the container is running
#
# "On" is the word next in the COMPOSE_PROFILES line of .env (compose.yaml gives the next-frontend service
# that profile). This script changes that one line and no other, then starts or stops the one container, so
# the choice also holds for every later "docker compose up" and for the server's weekly update job. nginx
# finds the container by name at each request and needs no restart.
#
# Reads .env (another file with ENV_FILE=...) and, when it is there, versions.env, the server's tested
# versions. The owner's decision, 2026-12-13: the new frontend is shown for a week at a time.
set -euo pipefail

cd "$(dirname "$0")/.."
ENV_FILE=${ENV_FILE:-.env}
SERVICE=next-frontend
PROFILE=next

usage() { sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
[ $# -eq 1 ] || usage
[ -f "$ENV_FILE" ] || { echo "$ENV_FILE is not here: copy example.env to .env first" >&2; exit 1; }

compose() {
    local files=$ENV_FILE
    [ -f versions.env ] && files=$files,versions.env
    COMPOSE_ENV_FILES=$files docker compose "$@"
}

# the profiles .env asks for, one per line, without quotes or spaces (the last COMPOSE_PROFILES line wins,
# as it does for Docker Compose)
profiles() {
    sed -n 's/^COMPOSE_PROFILES=//p' "$ENV_FILE" | tail -n 1 | tr -d "\"' " | tr ',' '\n' | sed '/^$/d'
}

is_on() { profiles | grep -qx "$PROFILE"; }

# write the COMPOSE_PROFILES line with the profiles given ($1, comma-separated), leaving every other line
# and the file's owner and mode as they are
write_profiles() {
    local new_line="COMPOSE_PROFILES=$1" tmp
    tmp=$(mktemp)
    if grep -q '^COMPOSE_PROFILES=' "$ENV_FILE"; then
        awk -v line="$new_line" '/^COMPOSE_PROFILES=/ { print line; next } { print }' "$ENV_FILE" > "$tmp"
    else
        { cat "$ENV_FILE"; echo "$new_line"; } > "$tmp"
    fi
    cat "$tmp" > "$ENV_FILE"
    rm -f "$tmp"
}

running() { [ -n "$(compose --profile "$PROFILE" ps --quiet --status running "$SERVICE" 2> /dev/null)" ]; }

case $1 in
    on)
        if ! is_on; then
            write_profiles "$( { profiles; echo "$PROFILE"; } | paste -sd, -)"
        fi
        compose up --build --detach "$SERVICE"
        echo "The Next.js frontend is on (COMPOSE_PROFILES=$(profiles | paste -sd, -) in $ENV_FILE)."
        ;;
    off)
        if is_on; then
            write_profiles "$(profiles | grep -vx "$PROFILE" | paste -sd, -)"
        fi
        compose --profile "$PROFILE" rm --stop --force "$SERVICE"
        echo "The Next.js frontend is off (COMPOSE_PROFILES=$(profiles | paste -sd, -) in $ENV_FILE)."
        ;;
    status)
        echo "$ENV_FILE asks for it: $(is_on && echo yes || echo no)"
        echo "the container is running: $(running && echo yes || echo no)"
        ;;
    *) usage ;;
esac
