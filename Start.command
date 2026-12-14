#!/bin/sh
set -eu
cd "$(dirname "$0")"
url=http://127.0.0.1:8000/
ready() {
    curl --noproxy '*' -fsS --max-time 2 "${url}accounts/login/" | grep -q 'Светоцех'
}
if ready; then
    open "$url"
    exit 0
fi
echo "Светоцех — $url"
echo "Оставьте окно открытым. Для остановки нажмите Ctrl+C."
(
    for i in $(seq 1 30); do
        sleep 1
        if ready 2>/dev/null; then open "$url"; exit 0; fi
    done
) &
exec ./start.sh
