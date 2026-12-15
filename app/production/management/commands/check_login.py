import getpass
import re
import subprocess
import sys
from http.cookiejar import CookieJar
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, build_opener

from django.contrib.auth import authenticate
from django.core.management import BaseCommand, CommandError, call_command

BASE = "http://127.0.0.1:8000"


def check_server(username, password):
    browser = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    login = BASE + "/accounts/login/"
    with browser.open(login, timeout=5) as response:
        page = response.read().decode()
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page)
    if "Светоцех" not in page or not token:
        raise CommandError("На порту 8000 не найдена форма входа Светоцеха.")
    form = urlencode(dict(username=username, password=password,
                          csrfmiddlewaretoken=token[1], next="/planning/")).encode()
    try:
        with browser.open(login, form, timeout=5) as response:
            if response.url != BASE + "/planning/":
                raise CommandError("Сервер отклонил вход. Проверьте базу запущенного сервера.")
        with browser.open(BASE + "/admin/", timeout=5) as response:
            if response.url != BASE + "/admin/":
                raise CommandError("Вход в приложение разрешён, в админку — нет.")
    finally:
        # После входа Django обновляет CSRF-токен.
        with browser.open(login, timeout=5) as response:
            token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', response.read().decode())
        if token:
            browser.open(BASE + "/accounts/logout/", urlencode(
                {"csrfmiddlewaretoken": token[1]}).encode(), timeout=5).close()


class Command(BaseCommand):
    help = "Проверить локальный вход в Светоцех и админку"

    def add_arguments(self, parser):
        parser.add_argument("username", nargs="?", default="max")

    def handle(self, *args, username, **options):
        if not sys.stdin.isatty():
            raise CommandError("Запустите команду в терминале.")
        password = getpass.getpass(f"Текущий пароль для {username} (ввод скрыт) — ")
        if not authenticate(username=username, password=password):
            if input("Пароль не подошёл. Сменить его? [да/нет] ").strip().lower() != "да":
                raise CommandError("Пароль оставлен без изменений.")
            call_command("changepassword", username)
            password = getpass.getpass("Повторите новый пароль для проверки входа — ")
            if not authenticate(username=username, password=password):
                raise CommandError("Пароль не совпал.")
        try:
            check_server(username, password)
        except (URLError, TimeoutError) as error:
            raise CommandError(f"Ошибка связи с сервером {BASE} — {error}. Проверьте ./start.sh") from error
        self.stdout.write(self.style.SUCCESS("Вход в приложение и админку проверен."))
        if sys.platform == "darwin" and input("Скопировать пароль в буфер обмена? [да/нет] ").strip().lower() == "да":
            subprocess.run(["/usr/bin/pbcopy"], input=password.encode(), check=True)
            self.stdout.write("Вставьте пароль через ⌘V. После входа скопируйте другой текст.")
        self.stdout.write(f"{BASE}/accounts/login/  •  {username}")
