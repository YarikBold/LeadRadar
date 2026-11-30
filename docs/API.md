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

## Поиск по Липецку

Префикс /api/v1/lipetsk. Внешний запрос выполняется только через POST /refresh с JSON `{"city":"lipetsk"}`. Свежий снимок возвращается с result=cached. При активном обновлении API возвращает 409. При квоте или паузе возвращает 429 и Retry-After. При сбое поставщика возвращает 503 с кодом ошибки. Предыдущий успешный снимок остаётся доступным.

| Метод | Путь | Назначение |
| --- | --- | --- |
| GET | /boundary | Геометрия Липецка и четырёх округов с версиями OSM |
| GET | /summary | Снимок, атрибуция, счётчики сайта и телефона, разбивка по категориям и округам |
| GET | /businesses | Страница результатов с limit и offset |
| GET | /map | GeoJSON точек, отфильтрованных по тем же правилам |
| POST | /refresh | Обновление снимка и возврат сводки |

Фильтры category, district, website_status, has_phone, has_address и has_rating можно комбинировать. Категория — точный OSM тег вида `shop=books`. Публикуемые статусы `NOT_TAGGED_IN_OSM` и `TAGGED_IN_OSM` отражают наличие URL в OSM. Фактическую доступность и принадлежность домена они не определяют.

### Аудит качества

GET /api/v1/lipetsk/quality возвращает сводку того же снимка, пересечения по тегам сайта, телефона и адреса, правила качества, связи исходных записей, пары на ручную проверку и примеры кандидатов. Сводка и аудит читаются в одной транзакции. Обновление статистики телефонов хранит агрегаты в snapshot.phone_quality.

Для карты и списка доступны `potential_lead=true` и `without_phone=true`. Фильтры применяются совместно с категорией, округом, состоянием сайта и контактными признаками. Dashboard передаёт обоим маршрутам одинаковый `snapshot_at` с часовой зоной. При смене снимка API возвращает 409 snapshot_changed, после чего Dashboard читает новую версию.

## Рейтинг и CRM Липецка

- GET /api/v1/lipetsk/top возвращает до 100 строк, агрегаты всей отфильтрованной выборки и варианты категорий и округов. Фильтры q, category, district, min_score, max_score и sort. Аргумент category можно повторять. После отбора первых 100 допустимы другие порядки отображения.
- GET /api/v1/lipetsk/top/audit возвращает канонические SQL-пересечения и распределение по типам организаций.
- GET /api/v1/lipetsk/top/qualification возвращает постраничный список UNCERTAIN для ручной проверки.
- GET /api/v1/lipetsk/top/export использует те же фильтры, format=csv или xlsx, scope=top, eligible, categories или phones. Для categories нужна категория, phones возвращает только лиды с доступным значением номера.
- GET /api/v1/lipetsk/organizations/{business_id} возвращает карточку OSM, расчёт и состояние CRM. Архивная CRM загружается и при исчезновении OSM-записи.
- GET /api/v1/lipetsk/crm и PUT /api/v1/lipetsk/crm/{business_id} читают список и сохраняют изменения. POST /api/v1/lipetsk/crm/{business_id}/website-checks записывает ручной результат и основание.
- Фильтр phone_and_full_address=true действует на карту и список каталога и сочетается с прежними фильтрами.
