workspace "Планирование выпуска" "Цех умного освещения" {
    model {
        planner = person "Планировщик" "Выбирает и утверждает план недели."
        analyst = person "Аналитик" "Готовит данные и проверяет расчёт."
        source = softwareSystem "Учётная система цеха" "Внешний источник заказов и остатков."
        system = softwareSystem "Планирование выпуска" "Сравнивает стратегии выпуска и проверяет потребность в закупках." {
            ui = container "Веб-интерфейс" "Показывает справочники и отчёты." "HTML, браузер"
            engine = container "Веб-приложение" "Рассчитывает выпуск и потребность в деталях." "Django, Python" {
                access = component "Доступ и справочники" "Проверяет права и выводит нормы." "Django"
                entry = component "Ввод и проверка" "Проверяет структуру, единицы и вероятности." "Python"
                flow = component "Оркестратор" "Запускает обе стратегии и проверяет ограничения." "Python"
                solver = component "Оптимизатор" "Планирует запасы и загрузку участков." "Python"
                supply = component "Расчёт закупок" "Сверяет сроки поступлений и потребность." "Python"
                report = component "Формирование отчёта" "Готовит таблицы, риски и цену гарантии." "Python"
            }
            files = container "База данных" "Изделия, участки, нормы и результаты." "PostgreSQL"
        }
        analyst -> system "Проверяет расчёт" "HTTPS"
        source -> system "Передаёт заказы и остатки" "Файл JSON"
        planner -> system "Сравнивает планы" "HTTPS"
        analyst -> ui "Запускает задачу" "HTTPS"
        source -> entry "Передаёт выгрузку" "Файл JSON"
        planner -> ui "Читает отчёт" "HTTPS"
        engine -> files "Читает и сохраняет данные" "SQL"
        ui -> engine "Передаёт запросы" "HTTPS"
        ui -> entry "Передаёт запрос" "HTTPS"
        ui -> access "Запрашивает справочники" "HTTPS"
        access -> files "Читает нормы и остатки" "SQL"
        entry -> files "Читает данные" "SQL"
        entry -> flow "Передаёт проверенную задачу" "Python API"
        flow -> solver "Получает планы выпуска" "Python API"
        flow -> supply "Проверяет снабжение" "Python API"
        flow -> report "Передаёт результаты" "Python API"
        report -> files "Сохраняет отчёт и журнал" "SQL"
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
