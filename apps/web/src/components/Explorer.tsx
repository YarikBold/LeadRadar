import { lazy, Suspense, useEffect, useState } from 'react'
import {
  api, ApiError, categoryLabel, date, emptyFilters, number, pageSize, websiteLabel,
  type Boundary, type Business, type BusinessMap, type BusinessPage, type Filters,
  type Summary, type WebsiteStatus,
} from '../lipetsk'

import QualityPanel from './QualityPanel'

const CityMap = lazy(() => import('./CityMap'))

const metrics = [
  ['total', 'Всего организаций'],
  ['without_website', 'Без указанного сайта'],
  ['with_website', 'С указанным сайтом'],
  ['without_phone', 'Без телефона в OSM'],
] as const

const conditions = [
  ['has_phone', 'Есть телефон'],
  ['has_address', 'Есть адрес'],
  ['has_rating', 'Есть рейтинг'],
] as const

function errorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 409) return 'Обновление уже выполняется. Подождите и повторите попытку.'
    if (error.status === 429) {
      const minutes = Math.max(1, Math.ceil(error.retryAfter / 60))
      return `Источник просит подождать. Повторите попытку через ${minutes} мин.`
    }
  }
  return 'Не удалось обновить данные. Сохранённый снимок остаётся доступным.'
}

export default function Explorer() {
  const [summary, setSummary] = useState<Summary>()
  const [boundary, setBoundary] = useState<Boundary>()
  const [filters, setFilters] = useState<Filters>(emptyFilters)
  const [page, setPage] = useState(0)
  const [points, setPoints] = useState<BusinessMap>()
  const [results, setResults] = useState<BusinessPage>()
  const [selected, setSelected] = useState<Business>()
  const [refreshing, setRefreshing] = useState(false)
  const [notice, setNotice] = useState('')
  const [readError, setReadError] = useState(false)
  const [resultsError, setResultsError] = useState(false)
  const [mapError, setMapError] = useState(false)
  const [revision, setRevision] = useState(0)

  const filterQuery = new URLSearchParams(
    Object.entries(filters).filter(([, value]) => value).map(([key, value]) => [key, String(value)]),
  ).toString()

  useEffect(() => {
    const controller = new AbortController()
    const options = { signal: controller.signal }
    setReadError(false)
    void Promise.all([api<Summary>('/summary', options), api<Boundary>('/boundary', options)])
      .then(([current, area]) => {
        if (!controller.signal.aborted) {
          setSummary(current)
          setBoundary(area)
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setReadError(true)
      })
    return () => controller.abort()
  }, [revision])

  const snapshotDate = summary?.snapshot?.refreshed_at
  const hasSnapshot = Boolean(snapshotDate)

  useEffect(() => {
    const controller = new AbortController()
    setMapError(false)
    if (snapshotDate) {
      const params = new URLSearchParams(filterQuery)
      params.set('snapshot_at', snapshotDate)
      void api<BusinessMap>(`/map?${params}`, { signal: controller.signal })
        .then((data) => { if (!controller.signal.aborted) setPoints(data) })
        .catch((error: unknown) => {
          if (!controller.signal.aborted) {
            if (error instanceof ApiError && error.status === 409) setRevision((value) => value + 1)
            else setMapError(true)
          }
        })
    }
    return () => controller.abort()
  }, [filterQuery, snapshotDate])

  useEffect(() => {
    const controller = new AbortController()
    setResultsError(false)
    if (snapshotDate) {
      const params = new URLSearchParams(filterQuery)
      params.set('snapshot_at', snapshotDate)
      params.set('limit', String(pageSize))
      params.set('offset', String(page * pageSize))
      void api<BusinessPage>(`/businesses?${params}`, { signal: controller.signal })
        .then((data) => { if (!controller.signal.aborted) setResults(data) })
        .catch((error: unknown) => {
          if (!controller.signal.aborted) {
            if (error instanceof ApiError && error.status === 409) setRevision((value) => value + 1)
            else setResultsError(true)
          }
        })
    }
    return () => controller.abort()
  }, [filterQuery, page, snapshotDate])

  function changeFilters(next: Filters) {
    if (Object.keys(next).every((key) => next[key as keyof Filters] === filters[key as keyof Filters])) return
    setFilters(next)
    setPage(0)
    setSelected(undefined)
    setPoints(undefined)
    setResults(undefined)
  }

  async function refresh() {
    setRefreshing(true)
    setNotice('')
    try {
      const current = await api<Summary & { result: 'updated' | 'cached' }>('/refresh', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ city: 'lipetsk' }),
        signal: AbortSignal.timeout(155_000),
      })
      setSummary(current)
      setPage(0)
      setSelected(undefined)
      if (current.result === 'updated') {
        setPoints(undefined)
        setResults(undefined)
      }
      if (readError) setRevision((previous) => previous + 1)
      setNotice(current.result === 'cached' ? 'Использован свежий сохранённый снимок.' : 'Снимок обновлён.')
    } catch (error) {
      setNotice(errorMessage(error))
    } finally {
      setRefreshing(false)
    }
  }

  return (
    <div className="explorer">
      <header className="site-header">
        <div className="frame toolbar">
          <a className="wordmark" href="/"><span className="brand-icon" aria-hidden="true" />LeadRadar <span>RU</span></a>
          <a className="diagnostic-link" href="/status">Состояние системы</a>
        </div>
      </header>
      <main className="frame workspace">
        <section className="intro">
          <div>
            <p className="eyebrow">Поиск организаций</p>
            <h1>Липецк</h1>
            <p className="snapshot">
              {snapshotDate
                ? `Снимок от ${date.format(new Date(snapshotDate))} · ${summary?.snapshot?.provider === 'vk_maps' ? 'VK Maps Overpass' : 'резервный Overpass'}`
                : 'Данные OpenStreetMap в административной границе города'}
            </p>
          </div>
          <button type="button" className="primary refresh" disabled={refreshing} onClick={() => void refresh()}>
            <span aria-hidden="true">↻</span> {refreshing ? 'Обновляем данные…' : 'Обновить данные'}
          </button>
        </section>

        {notice && <p className="feedback" role="status">{notice}</p>}
        {readError && <p className="feedback" role="alert">
          Не удалось загрузить каталог. <button type="button" className="text-action" onClick={() => setRevision((value) => value + 1)}>Повторить</button>
        </p>}

        <section className="metrics" aria-label="Статистика снимка">
          {metrics.map(([key, label]) => (
            <div className={`metric ${key === 'without_website' ? 'metric-accent' : ''}`} key={key}>
              <span>{label}</span>
              <strong>{hasSnapshot && summary ? number.format(summary[key]) : '—'}</strong>
            </div>
          ))}
        </section>

        <QualityPanel snapshotDate={snapshotDate} onFilter={changeFilters} />

        <section className="panel filter-panel" aria-label="Фильтры">
          <div className="filter-head">
            <h2>Фильтры</h2>
            <button className="text-action" type="button" onClick={() => changeFilters(emptyFilters)}
              disabled={!filterQuery}>Сбросить</button>
          </div>
          <div className="selects">
            <label><span id="category-label">Категория бизнеса</span>
              <select aria-labelledby="category-label" value={filters.category} onChange={(event) => changeFilters({ ...filters, category: event.target.value })}>
                <option value="">Все категории</option>
                {summary?.categories.map(({ category, count }) =>
                  <option key={category} value={category}>{categoryLabel(category)} · {number.format(count)}</option>)}
              </select>
            </label>
            <label><span id="district-label">Округ</span>
              <select aria-labelledby="district-label" value={filters.district} onChange={(event) => changeFilters({ ...filters, district: event.target.value })}>
                <option value="">Все округа</option>
                {summary?.districts.filter((item) => item.district).map(({ district }) =>
                  <option key={district} value={district ?? ''}>{district}</option>)}
              </select>
            </label>
            <label><span id="website-label">Статус сайта в OSM</span>
              <select aria-labelledby="website-label" value={filters.website_status} onChange={(event) =>
                changeFilters({ ...filters, website_status: event.target.value as WebsiteStatus | '' })}>
                <option value="">Любой статус</option>
                <option value="NOT_TAGGED_IN_OSM">Сайт не указан</option>
                <option value="TAGGED_IN_OSM">Сайт указан</option>
              </select>
            </label>
          </div>
          <div className="checks">
            <label>
              <input type="checkbox" checked={filters.website_status === 'NOT_TAGGED_IN_OSM'}
                onChange={(event) => changeFilters({ ...filters, website_status: event.target.checked ? 'NOT_TAGGED_IN_OSM' : '' })} />
              Только без указанного сайта
            </label>
            <label>
              <input type="checkbox" checked={filters.potential_lead}
                onChange={(event) => changeFilters({ ...filters, potential_lead: event.target.checked })} />
              Кандидаты в лиды
            </label>
            <label>
              <input type="checkbox" checked={filters.without_phone}
                onChange={(event) => changeFilters({
                  ...filters, without_phone: event.target.checked,
                  has_phone: event.target.checked ? false : filters.has_phone,
                })} />
              Без телефона
            </label>
            {conditions.map(([key, label]) => <label key={key}>
              <input type="checkbox" checked={filters[key]} onChange={(event) =>
                changeFilters({
                  ...filters, [key]: event.target.checked,
                  without_phone: key === 'has_phone' && event.target.checked ? false : filters.without_phone,
                })} />
              {label}
            </label>)}
          </div>
        </section>

        <div className="explore-grid">
          <section className="panel map-panel">
            <div className="panel-heading">
              <h2>Карта Липецка</h2>
              {points && <span className="muted">{number.format(points.features.length)} на карте</span>}
            </div>
            {boundary ? (
              <Suspense fallback={<div className="map-placeholder">Загрузка карты…</div>}>
                <CityMap boundary={boundary} points={points} selected={selected} />
              </Suspense>
            ) : <div className="map-placeholder">{readError ? 'Граница не загрузилась' : 'Загрузка карты…'}</div>}
            {mapError && <p role="alert" className="map-feedback">Не удалось загрузить точки организаций.</p>}
            <div className="legend">
              <span><i className="dot missing" /> Сайт не указан</span>
              <span><i className="dot listed" /> Сайт указан</span>
            </div>
          </section>
          <aside className="panel breakdown" aria-label="Разбивка по Липецку">
            <h2>По округам</h2>
            <div className="breakdown-list">
              {summary?.districts.map(({ district, count }) => (
                <button type="button" className="breakdown-item" key={district ?? 'unknown'}
                  disabled={!district} aria-pressed={!!district && filters.district === district}
                  onClick={() => changeFilters({ ...filters, district: filters.district === district ? '' : district ?? '' })}>
                  <span>{district ?? 'Округ не определён'}</span><strong>{hasSnapshot ? number.format(count) : '—'}</strong>
                </button>
              ))}
            </div>
            <h2>По категориям</h2>
            {summary?.categories.length ? (
              <>
                <div className="breakdown-list">
                  {summary.categories.slice(0, 5).map(({ category, count }) => (
                    <button type="button" className="breakdown-item" key={category}
                      aria-pressed={filters.category === category}
                      onClick={() => changeFilters({ ...filters, category: filters.category === category ? '' : category })}>
                      <span>{categoryLabel(category)}</span><strong>{number.format(count)}</strong>
                    </button>
                  ))}
                </div>
                {summary.categories.length > 5 && <details className="all-categories">
                  <summary>Все категории · {number.format(summary.categories.length)}</summary>
                  <ul>
                    {summary.categories.slice(5).map(({ category, count }) => <li key={category}>
                      <button type="button" className="breakdown-item" aria-pressed={filters.category === category}
                        onClick={() => changeFilters({ ...filters, category: filters.category === category ? '' : category })}>
                        <span>{categoryLabel(category)}</span><strong>{number.format(count)}</strong>
                      </button>
                    </li>)}
                  </ul>
                </details>}
              </>
            ) : <p className="muted">{hasSnapshot ? 'Категорий нет' : 'Категории появятся после обновления'}</p>}
          </aside>
        </div>

        <section className="panel result-panel">
          <div className="panel-heading">
            <h2>Организации</h2>
            {results && <span className="muted">{number.format(results.total)} по фильтрам</span>}
          </div>
          {resultsError ? <p className="table-message" role="alert">Не удалось загрузить результаты.</p>
            : !hasSnapshot ? <p className="table-message">Обновите данные, чтобы загрузить первый снимок Липецка.</p>
            : !results ? <p className="table-message" role="status">Загрузка организаций…</p>
            : !results.total ? <p className="table-message">По выбранным фильтрам ничего не найдено.</p>
            : <>
              <div className="table-wrap" role="region" tabIndex={0} aria-label="Таблица организаций">
                <table>
                  <thead><tr><th>Организация</th><th>Категория</th><th>Округ / адрес</th><th>Сайт в OSM</th><th>Телефон</th><th>Рейтинг</th></tr></thead>
                  <tbody>
                    {results.items.map((item) => <tr key={item.id}>
                      <td>
                        <button type="button" className="place" onClick={() => setSelected({ ...item })}
                          aria-label={`Показать на карте: ${item.name}`}>{item.name}</button>
                        <a className="osm-link" href={`https://www.openstreetmap.org/${item.osm_type}/${item.osm_id}`} target="_blank" rel="noreferrer">Открыть в OSM ↗</a>
                      </td>
                      <td>{categoryLabel(item.category)}</td>
                      <td>{item.district ?? '—'}{item.address && <span className="address">{item.address}</span>}</td>
                      <td><span className={`site-tag ${item.website_status === 'NOT_TAGGED_IN_OSM' ? 'tag-missing' : ''}`}>{websiteLabel(item.website_status)}</span></td>
                      <td>{item.has_phone ? 'Есть' : '—'}</td>
                      <td>{item.rating === null ? '—' : number.format(item.rating)}</td>
                    </tr>)}
                  </tbody>
                </table>
              </div>
              <div className="pagination">
                <span className="muted">{number.format(page * pageSize + 1)}–{number.format(Math.min((page + 1) * pageSize, results.total))} из {number.format(results.total)}</span>
                <div>
                  <button type="button" disabled={page === 0} onClick={() => { setResults(undefined); setPage(page - 1) }}>Назад</button>
                  <button type="button" disabled={(page + 1) * pageSize >= results.total}
                    onClick={() => { setResults(undefined); setPage(page + 1) }}>Далее</button>
                </div>
              </div>
            </>}
        </section>
        <footer>
          <p>Отсутствие тега в OpenStreetMap не подтверждает отсутствие сайта.</p>
          <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors · ODbL 1.0</a>
        </footer>
      </main>
    </div>
  )
}
