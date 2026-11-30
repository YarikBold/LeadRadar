# LeadRadar RU

Поиск организаций в административной границе Липецка по данным OpenStreetMap для локального размещения.

- [Техническое задание](docs/TECHNICAL_SPEC.md)
- [План и критерии приёмки](docs/IMPLEMENTATION_PLAN.md)
- [Архитектура и ADR](docs/ARCHITECTURE.md)
- [Права на данные](docs/DATA_RIGHTS.md)
- [Отчёт об аудите данных и лидах Липецка](docs/DATA_QUALITY_LIPETSK.md)
- [Этап 2 · Квалификация и TOP 100](docs/LEAD_RANKING_LIPETSK.md)
- [Контракт и синтетические примеры 2ГИС](packages/contracts/twogis/README.md)

Проверка синтетических фикстур выполняется командой `python -B -m unittest discover -s tests -v`.

## Запуск

```sh
docker compose up --build --wait
```

Откройте [карту Липецка](http://127.0.0.1:8080) и нажмите **Обновить данные** для первого импорта. FastAPI обращается к VK Maps Overpass и сохраняет результат в PostgreSQL/PostGIS. Карта, фильтры и статистика используют этот снимок. Сервисная панель доступна по [пункту состояния](http://127.0.0.1:8080/status), контракт API можно открыть в [Swagger](http://127.0.0.1:8080/docs).

Для проверки запуска выполните `make smoke`. `make check` выполняет тесты, линтер и сборку. [Локальная разработка](docs/runbooks/local-development.md), [Обновление данных Липецка](docs/runbooks/lipetsk-osm.md), [API](docs/API.md).

Для закрытого доступа с iPhone используйте [инструкцию HTTPS-развёртывания](docs/runbooks/https-deployment.md). Технические наблюдения о сайтах и ручные решения CRM доступны в карточке организации.
