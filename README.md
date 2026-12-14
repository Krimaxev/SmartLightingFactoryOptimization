# Планирование выпуска умных ламп и светильников

[Методы оптимизации](docs/optimization_methods/report.md) · [Проектирование ИС](docs/system_project/projects.md)

## Быстрый старт

На настроенном рабочем месте PostgreSQL 18 используется по адресу 127.0.0.1:5433. Из корня проекта выполните `./start.sh` и откройте [планирование](http://127.0.0.1:8000/planning/) или [историю](http://127.0.0.1:8000/history/). При перезапуске история сохраняется. Параметры подключения переопределяются переменными PGHOST, PGPORT, PGUSER, PGDATABASE и PGPASSWORD.

Для демонстрации без установленной базы есть отдельный сценарий `./demo.sh` с [временными данными](app/README.md). Он требует Python 3.12 и Node.js 22 с npm.

## Документы проекта

1. [Анализ](docs/01_analysis.md)
2. [Математическая постановка](docs/02_formulation.md)
3. [Декомпозиция](docs/03_solution_scheme.md)
4. [Схемы алгоритмов](docs/04_algorithm.md)
5. [Эксперимент](docs/05_example.md)
6. [Выводы](docs/06_conclusion.md)
7. [Проектирование ИС](docs/design/design-document.md)

Django читает справочники PostgreSQL, сравнивает выпуск на 1–12 недель, сохраняет историю пользователя и выгружает JSON. Расчёт экономики пока запускается отдельно командами `python3 app/costs.py` и `python3 app/economics.py`.

## Локальный запуск на macOS

Инструкция для новой установки. Нужны Python 3.12 и запущенный PostgreSQL. В примере порт 5433, для стандартного порта задайте 5432. Из корня проекта установите зависимости.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Если своей базы ещё нет, администратор PostgreSQL один раз создаёт отдельную роль и базу. Для паролей используются интерактивные запросы.

```sh
export PGPORT=5433
createuser -h 127.0.0.1 -U postgres --pwprompt lighting
createdb -h 127.0.0.1 -U postgres -O lighting lighting
```

Укажите параметры в окружении терминала или конфигурации Rider. Пример для zsh создаёт локальный ключ при первом запуске. Каталог .local исключён из Git.

```sh
mkdir -p .local
test -s .local/secret || (umask 077; python -c 'import secrets; print(secrets.token_urlsafe(64))' > .local/secret)
export DJANGO_SECRET_KEY="$(cat .local/secret)"
export DJANGO_DEBUG=1 PGHOST=127.0.0.1 PGPORT=5433 PGUSER=lighting PGDATABASE=lighting
read -rs 'PGPASSWORD?Пароль роли lighting: '
export PGPASSWORD
python app/manage.py migrate
python app/manage.py seed_factory
python app/manage.py createsuperuser
python app/manage.py runserver
```

[Главная страница](http://127.0.0.1:8000/) · [Администрирование](http://127.0.0.1:8000/admin/)

Создание суперпользователя требуется однократно. Для обычных пользователей назначьте группу «Аналитик» или «Планировщик». Команда seed_factory добавляет недостающие записи, сохраняя существующие значения. Для повторного запуска активируйте окружение, задайте переменные и выполните runserver. Режим отладки предназначен для локальной разработки.

## Проверка

```sh
python app/manage.py check
./start.sh test production optimization --keepdb
```

На этом рабочем месте создана отдельная база test_lighting. На новой установке администратор заранее создаёт пустую тестовую базу командой `createdb -h 127.0.0.1 -p 5433 -U postgres -O lighting test_lighting`. Флаг --keepdb позволяет запускать тесты без выдачи роли приложения права создания баз. Тесты проверяют вход, отказ в доступе, чтение справочников и сохранение остатков при повторном заполнении.

## Оптимизатор

Для расчёта на три и двенадцать недель из корня проекта база данных не требуется.

```sh
python3 -m app.optimization.examples
python3 -m unittest app.optimization.test_solver -v
```

[Ручное решение и разбор сценариев](docs/optimization_methods/report.md#12-ручной-расчёт-на-три-недели). Веб-интерфейс использует тот же решатель.


## Этапы разработки

- Модель цеха и однонедельная калькуляция.
- Архитектура, справочники и разграничение доступа.
- Многоэтапный расчёт и независимые проверки.
- Интеграция с Django, минимакс, журнал и обмен JSON.
- Постоянный PostgreSQL 18, сравнение режимов на графике и повтор расчёта из истории.

Общая кодовая база двух дисциплин — [SmartLightingFactoryOptimization](https://github.com/Krimaxev/SmartLightingFactoryOptimization).
