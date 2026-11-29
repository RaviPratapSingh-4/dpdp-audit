#!/bin/sh
# Phase 8f. Starts as root only long enough to install the egress rules (EGRESS_FILTER=1 needs cap NET_ADMIN),
# then drops to appuser with no capabilities and runs the command. Fails closed: no rules, no start.
set -eu

if [ "${EGRESS_FILTER:-0}" = "1" ]; then
  IPT=""
  for c in iptables iptables-legacy iptables-nft; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -S OUTPUT >/dev/null 2>&1; then IPT="$c"; break; fi
  done
  if [ -z "$IPT" ]; then
    echo "egress filter: no working iptables (the container needs cap_add NET_ADMIN)" >&2
    exit 1
  fi
  REJECT="-j REJECT --reject-with icmp-admin-prohibited"
  $IPT -F OUTPUT
  $IPT -A OUTPUT -o lo -j ACCEPT
  $IPT -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
  for e in $(echo "${EGRESS_ALLOW:-}" | tr ',' ' '); do
    $IPT -A OUTPUT -d "${e%%:*}" -p tcp --dport "${e##*:}" -j ACCEPT
  done
  for net in 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 172.16.0.0/12 192.168.0.0/16 224.0.0.0/4 240.0.0.0/4; do
    $IPT -A OUTPUT -d "$net" $REJECT
  done
  # IPv6 is normally off in the compose network; if it is on, allow loopback and replies only.
  IPT6="$(echo "$IPT" | sed 's/iptables/ip6tables/')"
  if command -v "$IPT6" >/dev/null 2>&1 && "$IPT6" -S OUTPUT >/dev/null 2>&1; then
    $IPT6 -F OUTPUT
    $IPT6 -A OUTPUT -o lo -j ACCEPT
    $IPT6 -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
    $IPT6 -A OUTPUT -j REJECT
  fi
  echo "egress filter active: allow ${EGRESS_ALLOW:-nothing private}; private, loopback and link-local ranges blocked" >&2
fi

export HOME=/home/appuser
exec setpriv --reuid=10001 --regid=10001 --clear-groups --bounding-set=-all --inh-caps=-all --no-new-privs "$@"
