# HTTP API

## Доступно в этапе 1

| Метод | Путь | Ответ |
| --- | --- | --- |
| GET | /health | 200, status=ok, процесс API отвечает |
| GET | /ready | 200, status=ready, если PostGIS и Redis доступны. 503, status=not_ready, если хотя бы одна проверка завершилась ошибкой |
| GET | /openapi.json | Схема реализованных маршрутов |
| GET | /docs | Swagger UI |

Состояния отдельных зависимостей — ok и unavailable. Подробности соединения не возвращаются. Веб-страница использует /ready через тот же origin.

## Целевые маршруты версии 1.0

- Поиск — POST и GET /api/v1/search-jobs, GET /api/v1/search-jobs/{id}, POST /api/v1/search-jobs/{id}/cancel и /resume, GET /api/v1/search-jobs/{id}/results.
- Организации — GET /api/v1/businesses, GET и PATCH /api/v1/businesses/{id}, POST /api/v1/businesses/{id}/verify-website, GET /api/v1/businesses/{id}/history.
- CRM — GET и POST /api/v1/lists, POST /api/v1/lists/{id}/items, PATCH /api/v1/lists/{id}/items/{item_id}.
- Экспорт — POST /api/v1/exports, GET /api/v1/exports/{id} и /api/v1/exports/{id}/download.
- Настройки — GET /api/v1/categories и /api/v1/providers.
