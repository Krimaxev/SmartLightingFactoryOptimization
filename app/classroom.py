"""Create a disposable database, run both solvers and serve only on loopback."""
import argparse
import json
import os
import secrets
import tempfile
import webbrowser
from pathlib import Path

import django


def populate():
    from django.contrib.auth.models import User
    from django.core.management import call_command
    from optimization.api import solve_model
    from production.models import Calculation
    from production.planning import compare

    call_command("migrate", interactive=False, verbosity=0)
    call_command("seed_factory")
    password = secrets.token_hex(5)
    user = User.objects.create_user("demo", password=password)
    call_command("grant_editor", user.username)
    call_command("grant_accounts", user.username)
    data = Path(__file__).resolve().parent / "data/experiments"
    for number in range(18, 24):
        name = "model" if number <= 20 else "demand"
        task = json.loads((data / f"{name}-{number}.json").read_text(encoding="utf-8"))
        if name == "model":
            inputs = {"kind": "milp", "model": task}
            result = solve_model(task)
        else:
            inputs, result = compare(task)
        Calculation.objects.create(pk=number, author=user, inputs=inputs, result=result)
    return password


def check(password):
    from django.test import Client
    from production.models import Calculation

    client = Client(HTTP_HOST="127.0.0.1")
    if not client.login(username="demo", password=password):
        raise RuntimeError("Вход в демонстрацию не выполнен")
    for path in ["/", "/admin/auth/user/", "/model/", "/planning/",
                 "/history/?type=models", "/history/?type=scenarios",
                 "/planning/23/copy/", "/model/19/", "/planning/19/export/"]:
        if client.get(path).status_code != 200:
            raise RuntimeError(path)
    targets = [26419200, 27847012.95, 20771600, 415467.42, 252328.16, 20032.86]
    for pk, target in enumerate(targets, 18):
        result = Calculation.objects.get(pk=pk).result
        value = result["value" if pk <= 20 else "delta"]
        if abs(value - target) > .005 or client.get(f"/planning/{pk}/").status_code != 200:
            raise RuntimeError(f"Расчёт №{pk}: {value}")
    print("OK · вход, страницы, экспорт, шесть расчётов")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8124)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="svet-") as directory:
        os.environ.update(DJANGO_SETTINGS_MODULE="factory.classroom", DJANGO_DEBUG="0",
                          DJANGO_SECRET_KEY=secrets.token_urlsafe(48),
                          CLASSROOM_DATABASE=str(Path(directory) / "demo.sqlite3"))
        django.setup()
        from django.db import connections
        from django.contrib.staticfiles.handlers import StaticFilesHandler
        from django.core.wsgi import get_wsgi_application
        from wsgiref.simple_server import make_server
        try:
            print("Готовлю учебный цех и шесть расчётов…", flush=True)
            password = populate()
            if args.check:
                return check(password)
            handler = StaticFilesHandler(get_wsgi_application())
            with make_server("127.0.0.1", args.port, handler) as server:
                url = f"http://127.0.0.1:{server.server_port}/history/?type=models"
                print(f"{url}\nЛогин demo   Пароль {password}\nОстановка и удаление базы — Ctrl+C", flush=True)
                if not args.no_browser:
                    webbrowser.open(url)
                server.serve_forever()
        finally:
            connections.close_all()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
