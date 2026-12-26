#!/bin/bash
# Certbot deploy hook for the production Compose host. All paths stay on the host.
set -euo pipefail
umask 077
cd /srv/lamb-hub
prod=.runtime/production
host=$(sed -n 's/^HUB_HOST=//p' "$prod/compose.env")
[[ $host =~ ^[a-z0-9][a-z0-9.-]*[a-z0-9]$ ]] || exit 1
live=/etc/letsencrypt/live/$host
tls=$prod/tls
mode=${1:-deploy}
case "$mode" in
    deploy) [[ ${RENEWED_LINEAGE:-} == "$live" ]] || exit 0 ;;
    --init|--reconcile) ;;
    *) exit 2 ;;
esac
exec 9>"$prod/tls-deploy.lock"
flock -w 60 9

fingerprint() {
    openssl x509 -noout -fingerprint -sha256
}
served() {
    timeout 6 openssl s_client -connect 127.0.0.1:443 -servername "$host" \
        -verify_hostname "$host" -verify_return_error </dev/null 2>/dev/null | fingerprint
}
nginx_reload() {
    ./hub-compose exec -T web nginx -t && ./hub-compose exec -T web nginx -s reload
}
switch_link() {
    local target=$1 name=$2
    ln -s "$target" "$tls/.$name.$$" && mv -Tf "$tls/.$name.$$" "$tls/$name"
}
check_endpoint() {
    local i
    for i in {1..10}; do
        sleep 1
        if [[ $(served) == "$expected" ]] && curl --noproxy '*' --max-time 5 -fsS \
            --resolve "$host:443:127.0.0.1" "https://$host/api/session/" -o /dev/null; then
            return 0
        fi
    done
    return 1
}

# Validate the exact files to be mounted, including the intermediate chain.
openssl verify -purpose sslserver -verify_hostname "$host" -untrusted "$live/chain.pem" "$live/cert.pem"
cat "$live/cert.pem" "$live/chain.pem" | cmp -s - "$live/fullchain.pem"
openssl x509 -checkend 86400 -noout -in "$live/cert.pem"
certkey=$(openssl x509 -pubkey -noout -in "$live/cert.pem")
privpub=$(openssl pkey -pubout -in "$live/privkey.pem")
[[ $certkey == "$privpub" ]]
expected=$(fingerprint <"$live/cert.pem")

if [[ $mode == --init ]]; then
    # Adopt only the same certificate that is already serving traffic.
    cmp -s "$live/fullchain.pem" "$tls/fullchain.pem"
    cmp -s "$live/privkey.pem" "$tls/privkey.pem"
    [[ $(served) == "$expected" ]]
    install -d -m 700 "$tls/releases"
elif [[ $mode == --reconcile ]] && cmp -s "$live/fullchain.pem" "$tls/fullchain.pem" \
        && cmp -s "$live/privkey.pem" "$tls/privkey.pem" && [[ $(served) == "$expected" ]]; then
    echo "TLS already current for $host"
    exit 0
fi

release=$(mktemp -d "$tls/releases/cert.XXXXXXXX")
install -m 600 "$live/fullchain.pem" "$live/privkey.pem" "$release/"
if [[ $mode == --init ]]; then
    [[ ! -e $tls/current && ! -L $tls/current ]]
    switch_link "${release#"$tls/"}" current
    switch_link current/fullchain.pem fullchain.pem
    switch_link current/privkey.pem privkey.pem
    ./hub-compose exec -T web nginx -t
    echo "TLS layout initialized for $host"
    exit 0
fi

[[ $(readlink "$tls/fullchain.pem") == current/fullchain.pem ]]
[[ $(readlink "$tls/privkey.pem") == current/privkey.pem ]]
previous=$(readlink "$tls/current")
[[ $previous == releases/cert.* && -d "$tls/$previous" ]]
rollback() {
    trap - EXIT
    echo "TLS deployment failed. Restoring previous certificate for $host" >&2
    switch_link "$previous" current
    nginx_reload
    exit 1
}
trap rollback EXIT
switch_link "${release#"$tls/"}" current
nginx_reload
check_endpoint
trap - EXIT
echo "TLS deployed and verified for $host"
