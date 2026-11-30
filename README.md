# LeadRadar RU

Платформа поиска организаций, проверки сайтов и ведения B2B-лидов для самоуправляемого размещения.

- [Техническое задание](docs/TECHNICAL_SPEC.md)
- [План и критерии приёмки](docs/IMPLEMENTATION_PLAN.md)
- [Архитектура и ADR](docs/ARCHITECTURE.md)
- [Права на данные](docs/DATA_RIGHTS.md)
- [Контракт и синтетические примеры 2ГИС](packages/contracts/twogis/README.md)

Проверка синтетических фикстур выполняется командой `python -B -m unittest discover -s tests -v`.

## Запуск

```sh
docker compose up --build --wait
```

[Состояние системы](http://127.0.0.1:8080) и [Swagger UI](http://127.0.0.1:8080/docs) доступны локально. Текущий этап проверяет готовность инфраструктуры. Для проверки запуска выполните `make smoke`, для тестов, линтера и сборки — `make check`. [Локальная разработка](docs/runbooks/local-development.md), [API](docs/API.md).
