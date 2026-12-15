#!/bin/sh
set -eu
cd "$(dirname "$0")"
# Открываем только версию, в которой есть конструктор.
ready() {
    curl --noproxy '*' -fsS --max-time 2 "${url}accounts/login/" | grep -q 'Светоцех' &&
    curl --noproxy '*' -sS -I --max-time 2 "${url}factory/product/new/" | grep -qi '^Location: /accounts/login/?next=/factory/product/new/'
}
for port in 8000 8001 8002; do
    url="http://127.0.0.1:$port/"
    if ready 2>/dev/null; then
        open "${url}model/"
        exit 0
    fi
    if ! curl --noproxy '*' -s --max-time 2 -o /dev/null "$url"; then break; fi
    if [ "$port" = 8002 ]; then
        echo "Порты 8000, 8001 и 8002 заняты. Остановите старый сервер и повторите запуск."
        exit 1
    fi
done
echo "Светоцех — ${url}model/"
echo "Оставьте окно открытым. Для остановки нажмите Ctrl+C."
(
    for i in $(seq 1 30); do
        sleep 1
        if ready 2>/dev/null; then open "${url}model/"; exit 0; fi
    done
) &
exec ./start.sh runserver "127.0.0.1:$port" --insecure --noreload
