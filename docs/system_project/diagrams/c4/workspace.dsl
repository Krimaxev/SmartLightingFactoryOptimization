workspace "Планирование выпуска" "Цех умного освещения" {
    model {
        planner = person "Планировщик" "Выбирает и утверждает план недели."
        analyst = person "Аналитик" "Готовит данные и проверяет расчёт."
        source = person "Оператор учётных записей" "Ведёт обычные записи пользователей."
        system = softwareSystem "Планирование выпуска" "Оптимизирует выпуск и сравнивает стратегии спроса." {
            ui = container "Веб-интерфейс" "Формы, графики и история." "HTML, JavaScript"
            engine = container "Веб-приложение" "Рассчитывает выпуск и потребность в деталях." "Django, Python" {
                access = component "Цех и доступ" "Права, нормативы, учётные записи." "Django"
                entry = component "Ввод и проверка" "Проверяет структуру, единицы и вероятности." "Python"
                builder = component "Конструктор" "Линейная модель, симплекс и ветвление." "Python"
                flow = component "Сценарии спроса" "Собирает задачу и восстанавливает путь." "Python"
                solver = component "Метод Беллмана" "Вызывает недельный симплекс и выбирает партии." "Python"
                supply = component "Контроль модулей B1" "Проверяет резерв по всем ветвям спроса." "Python"
                report = component "Личная история" "Снимки, повтор, удаление и экспорт." "Python"
            }
            files = container "База данных" "Изделия, участки, нормы и результаты." "PostgreSQL"
        }
        analyst -> system "Проверяет расчёт" "HTTP"
        source -> system "Управляет пользователями" "HTTP"
        planner -> system "Сравнивает планы" "HTTP"
        analyst -> ui "Запускает задачу" "HTTP"
        source -> ui "Открывает Django Admin" "HTTP"
        planner -> ui "Читает отчёт" "HTTP"
        engine -> files "Читает и сохраняет данные" "SQL"
        ui -> engine "Передаёт запросы" "HTTP"
        ui -> entry "Передаёт запрос" "HTTP"
        ui -> access "Запрашивает справочники" "HTTP"
        access -> files "Читает нормы и остатки" "SQL"
        flow -> files "Читает мощности" "SQL"
        entry -> flow "Передаёт сценарии" "Python API"
        entry -> builder "Передаёт модель" "Python API"
        builder -> report "Передаёт результат" "Python API"
        flow -> solver "Получает планы выпуска" "Python API"
        flow -> supply "Проверяет снабжение" "Python API"
        flow -> report "Передаёт результаты" "Python API"
        report -> files "Сохраняет и читает расчёты" "SQL"
    }
    views {
        systemContext system "Context" {
            include *
            autoLayout tb
        }
        container system "Containers" {
            include *
            autoLayout tb
        }
        component engine "Components" {
            include *
            autoLayout tb
        }
    }
}
