#!/usr/bin/env bash
set -e
printf 'Python: '; python3 --version
for f in /var/log/auth.log /var/log/apache2/access.log /var/log/apache2/error.log /var/log/suricata/eve.json; do [[ -r "$f" ]] && echo "READABLE $f" || echo "OPTIONAL/NOT READABLE $f"; done
