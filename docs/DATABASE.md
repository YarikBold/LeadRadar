# Схема хранения · план этапа 2

Ниже приведена целевая схема многопровайдерной платформы. Текущее хранение описано в разделе «Реализованный снимок Липецка». Основные ID — UUID, даты — timestamptz. Первичные ключи таблиц связей могут дополняться уникальными парами полей.

| Таблица | Поля и ограничения |
| --- | --- |
| users | id, email, password_hash, role, is_active, created_at. Уникальный нормализованный email |
| workspaces | id, name, owner_id, created_at |
| workspace_members | id, workspace_id, user_id, role. Уникальная пара workspace_id и user_id |
| providers | id, code, name, enabled, api_base_url, created_at. Уникальный code |
| provider_data_policies | id, provider_id, license_reference, allow_persist, allow_export, allow_derivatives, cache_ttl_seconds, allowed_fields, attribution_text, reviewed_at, expires_at. Версия политики и право показа по DATA_RIGHTS.md |
| categories | id, parent_id, name, slug, is_active |
| provider_categories | id, provider_id, region_code, external_category_id, category_id. Уникальный ключ в пределах источника и региона |
| businesses | id, name, normalized_name, country_code, region, city, address, latitude, longitude, location geography(Point,4326), category_id, website_status, lead_score, confidence_score, first_seen_at, last_seen_at, created_at, updated_at |
| business_sources | id, business_id, provider_id, external_id, source_url, first_seen_at, last_seen_at, source_updated_at, data_policy_id, field_provenance JSONB. Уникальная пара provider_id и external_id |
| business_contacts | id, business_id, source_id, contact_type, encrypted_value, normalized_hash, is_public_business_contact, personal_data_flag, created_at, expires_at |
| website_checks | id, business_id, status, candidate_url, check_method, confidence, evidence JSONB, checked_at, next_check_at |
| search_jobs | id, workspace_id, name, status, region_code, search_geometry geometry, categories JSONB, filters JSONB, providers JSONB, total_tiles, completed_tiles, found_count, created_at, started_at, finished_at, error_message |
| search_job_tiles | id, search_job_id, tile_geometry geometry, provider_id, status, page_cursor, attempts, found_count, error_message. Уникальный идентификатор работы с учётом географического участка и группы рубрик |
| search_job_businesses | id, search_job_id, business_id, first_found_at. Уникальная пара search_job_id и business_id |
| lead_lists | id, workspace_id, name, description, created_at |
| lead_list_items | id, lead_list_id, business_id, status, added_at. Уникальная пара lead_list_id и business_id |
| lead_notes | id, workspace_id, business_id, user_id, content, created_at, updated_at |
| exports | id, workspace_id, created_by, format, status, filters JSONB, file_path, created_at, expires_at |
| audit_logs | id, workspace_id, user_id, action, entity_type, entity_id, metadata JSONB, created_at |
| suppression_entries | id, workspace_id, business_id, reason, created_at. Уникальная пара workspace_id и business_id |

Репозитории получают workspace из авторизованного запроса. Доступ к глобальной организации подтверждается через разрешённое членство в результатах поиска или списке данного workspace. Источник хранит наблюдение, из которого после удаления или истечения политики можно исключить атрибуты и заново вычислить проекцию. Права, идентификаторы пользователя и причины отказа протоколируются без запрещённых значений.

Индексы — GiST на businesses.location и search_jobs.search_geometry. B-tree на businesses.category_id, businesses.website_status, businesses.lead_score, business_sources.external_id, нужных created_at и last_seen_at, связях workspace и статусах CRM. Уникальный индекс в business_sources покрывает (provider_id, external_id). При тестировании миграций отдельно проверить индексы, сортировку, уникальность, географическое расстояние и пересечение с границей.

## Реализованный снимок Липецка

Миграция 0001 создаёт osm_lipetsk_snapshot и osm_lipetsk_objects. Первая таблица хранит время снимка, время данных OSM, поставщика, число элементов и паузу повторного обращения. Вторая хранит отдельную строку на сочетание OSM type и ID, UUID, первичную категорию и все подходящие категории, точку PostGIS, округ, теги, статус URL, признаки контакта и адреса, рейтинг и дату получения. Отложенный внешний ключ canonical_id сохраняет связь между дубликатом и представителем группы. Признаки телефона и адреса объединяются в выдаче только для подтверждённых групп. Значения телефонов не сохраняются. Запись снимка и удаление неактуальных строк происходят в одной транзакции.

## Заготовка CRM

Миграция 0002 добавляет агрегаты телефонов к снимку и отдельную таблицу crm_lipetsk_leads. Первичный ключ business_id — постоянный UUID объекта из OSM. Обновление снимка не каскадирует в CRM. Отметка сайта, состояние проверки, состояние контакта и этап CRM независимы. Lead score допускает 0–100, NULL означает отсутствие оценки. last_checked_at хранит время фактической проверки с часовой зоной, notes — редакторские заметки. Накопленные данные OSM остаются в своих таблицах.

## Рейтинг и CRM этапа 2

Миграция 0003 переиспользует crm_lipetsk_leads и дополняет её стабильным ID, датами, приоритетом, признаком избранного и причиной отказа. Старые состояния CRM переводятся взаимно однозначно. lead_lipetsk_activities хранит пользовательские изменения и ручные проверки. lead_lipetsk_qualifications хранит последний расчёт на UUID объекта, с версией снимка и ключом настроек. Существующее поле CRM lead_score сохранено для совместимости. Рассчитанная оценка читается из таблицы квалификаций. Допущенные номера привязаны к версии снимка и исходному OSM ID.
