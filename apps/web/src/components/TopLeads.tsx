import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { api, apiRoot, categoryLabel, date, number, type Boundary, type Business, type BusinessMap } from '../lipetsk'
import { confidenceLabels, phoneLabels, saveLead, statusLabels, type Lead, type RankResult } from '../ranking'
import AppHeader from './AppHeader'
import LeadSections from './LeadSections'

const CityMap = lazy(() => import('./CityMap'))
const labels = {
  total: 'Всего потенциальных лидов', with_exportable_phone: 'С конкретным номером',
  phone_tag_without_value: 'Только телефонный тег', full_address: 'С полным адресом',
  average_score: 'Средний Lead Fit Score',
} as const
const levels = { VERY_PROMISING: 'Очень высокое соответствие', PROMISING: 'Высокое соответствие', MEDIUM: 'Среднее соответствие', LOW: 'Низкое соответствие' }
const kinds = { commercial: 'Коммерческие', non_commercial: 'Некоммерческие',
  public_institution: 'Государственные и муниципальные', uncertain: 'На ручную проверку' }
const blankFilters = { q: '', category: '', district: '', min_score: '', phone_value: '', sort: 'score_desc' }

function download(format: string, scope: string, query = '') {
  const params = new URLSearchParams(query)
  params.set('format', format)
  params.set('scope', scope)
  return `${apiRoot}/top/export?${params}`
}

export default function TopLeads() {
  const [result, setResult] = useState<RankResult>()
  const [boundary, setBoundary] = useState<Boundary>()
  const [base, setBase] = useState<RankResult>()
  const [audit, setAudit] = useState<{ counts: Record<string, number> } | null>()
  const [form, setForm] = useState(blankFilters)
  const [query, setQuery] = useState('')
  const [selection, setSelection] = useState<string[]>([])
  const [focused, setFocused] = useState<Business>()
  const [saved, setSaved] = useState<Record<string, boolean>>({})
  const [busy, setBusy] = useState('')
  const [failure, setFailure] = useState('')
  const [mapFailure, setMapFailure] = useState(false)
  const [loadVersion, setLoadVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal
    void api<Boundary>('/boundary', { signal }).then(setBoundary)
      .catch(() => { if (!signal.aborted) setMapFailure(true) })
    void api<{ counts: Record<string, number> } | null>('/top/audit', { signal }).then(setAudit)
      .catch(() => { if (!signal.aborted) setAudit(undefined) })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal
    setResult(undefined)
    setFailure('')
    void api<RankResult>(`/top?${query}`, { signal }).then((data) => {
      if (signal.aborted) return
      setResult(data)
      if (!query) setBase(data)
    }).catch(() => { if (!signal.aborted) setFailure('Не удалось загрузить рейтинг.') })
    return () => controller.abort()
  }, [query, loadVersion])

  const categories = [...(base?.facets.categories ?? [])].sort((a, b) => categoryLabel(a).localeCompare(categoryLabel(b), 'ru'))
  const districts = [...(base?.facets.districts ?? [])].sort()
  const points = useMemo<BusinessMap | undefined>(() => result ? ({
    type: 'FeatureCollection',
    features: result.items.map((row) => ({
      type: 'Feature', id: row.business_id,
      geometry: { type: 'Point', coordinates: [row.lon, row.lat] },
      properties: { name: row.name, website_status: row.website_status },
    })),
  }) : undefined, [result])

  async function add(row: Lead) {
    setBusy(row.business_id)
    setFailure('')
    try {
      await saveLead(row.business_id)
      setSaved((current) => ({ ...current, [row.business_id]: true }))
    } catch { setFailure('Не удалось сохранить карточку в CRM.') }
    finally { setBusy('') }
  }

  const categoryExport = new URLSearchParams(selection.map((value) => ['category', value])).toString()
  return (
    <>
      <AppHeader />
      <main className="frame workspace ranking-page">
        <section className="intro">
          <div>
            <p className="eyebrow">Коммерческие организации · Липецк</p>
            <h1>Активные лиды</h1>
            <p className="snapshot">TOP 100 по предварительному Lead Fit Score. Отсутствие сайта в OSM требует проверки.</p>
          </div>
          <a className="primary" href={download('xlsx', 'top', query)}>Скачать XLSX</a>
        </section>

        <LeadSections />
        <section className="metrics rank-metrics" aria-label="Статистика рейтинга">
          {Object.entries(labels).map(([key, title]) => {
            const value = result?.metrics[key as keyof typeof labels]
            return <div className="metric" key={key}><span>{title}</span><strong>{value == null ? '—' : number.format(value)}</strong></div>
          })}
        </section>
        {failure && <p className="feedback" role="alert">{failure}{' '}
          <button type="button" className="text-action" onClick={() => setLoadVersion((value) => value + 1)}>Повторить</button>
        </p>}

        <form className="panel rank-filter" aria-label="Фильтры рейтинга" onSubmit={(event) => {
          event.preventDefault()
          const next = new URLSearchParams(Object.entries(form).filter(([key, value]) => value && !(key === 'sort' && value === 'score_desc')))
          setFocused(undefined)
          setQuery(next.toString())
        }}>
          <div className="rank-field"><label htmlFor="lead-search">Название</label>
            <input id="lead-search" type="search" value={form.q} placeholder="Поиск организации" onChange={(event) => setForm({ ...form, q: event.target.value })} /></div>
          <div className="rank-field"><label htmlFor="lead-category">Категория</label>
            <select id="lead-category" value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })}>
              <option value="">Все категории</option>
              {categories.map((category) => <option value={category} key={category}>{categoryLabel(category)}</option>)}
            </select></div>
          <div className="rank-field"><label htmlFor="lead-district">Округ</label>
            <select id="lead-district" value={form.district} onChange={(event) => setForm({ ...form, district: event.target.value })}>
              <option value="">Все округа</option>
              {districts.map((district) => <option value={district} key={district}>{district}</option>)}
            </select></div>
          <div className="rank-field"><label htmlFor="lead-score">Мин. оценка</label>
            <input id="lead-score" type="number" min={0} max={100} value={form.min_score} placeholder="0" onChange={(event) => setForm({ ...form, min_score: event.target.value })} /></div>
          <div className="rank-field"><label htmlFor="lead-sort">Сортировка</label>
            <select id="lead-sort" value={form.sort} onChange={(event) => setForm({ ...form, sort: event.target.value })}>
              <option value="score_desc">По убыванию оценки</option>
              <option value="score_asc">По возрастанию оценки</option>
              <option value="name">По названию</option>
              <option value="updated">По дате обновления</option>
            </select></div>
          <label className="lead-phone-filter"><input type="checkbox" checked={Boolean(form.phone_value)} onChange={(event) =>
            setForm({ ...form, phone_value: event.target.checked ? 'true' : '' })} /> Есть конкретный номер телефона</label>
          <button type="submit" className="primary">Применить</button>
          {query && <button type="button" className="text-action" onClick={() => {
            setForm(blankFilters); setQuery(''); setFocused(undefined)
          }}>Сбросить</button>}
        </form>

        <div className="ranking-grid">
          <section className="panel ranked-results" aria-labelledby="ranked-results-heading">
            <div className="panel-heading">
              <h2 id="ranked-results-heading">Рейтинг</h2>
              <span className="muted">{result ? `${number.format(result.items.length)} из ${number.format(result.metrics.total)}` : 'Загрузка…'}</span>
            </div>
            {result?.items.length === 0 && <p className="table-message">По выбранным условиям лидов нет.</p>}
            {result?.items.map((row) => (
              <article className="ranked-lead" key={row.business_id}>
                <span className="rank-position">{row.rank}</span>
                <div className="ranked-copy">
                  <h3><a href={`/top/organization/${row.business_id}`}>{row.name}</a></h3>
                  <p>{categoryLabel(row.category)} · {row.district ?? 'Округ не указан'}</p>
                  <p>{row.address}</p>
                  <p>{row.phone ? <a href={`tel:${row.phone}`}>{row.phone}</a> : phoneLabels[row.phone_status]} · {statusLabels[row.verification_status]}</p>
                  <p className="muted">{row.review_reason}</p>
                  <div className="rank-actions">
                    <button className="text-action" type="button" onClick={() => {
                      setFocused({ ...row, id: row.business_id, rating: null })
                      document.getElementById('rank-map')?.scrollIntoView({ block: 'nearest' })
                    }}>На карте</button>
                    {row.crm_id || saved[row.business_id] ? <a href={`/top/organization/${row.business_id}#crm`}>В CRM</a>
                      : <button className="text-action" type="button" disabled={Boolean(busy)} onClick={() => void add(row)}>В CRM</button>}
                  </div>
                </div>
                <div className="ranked-score">
                  <strong>{row.score}</strong><span>{levels[row.score_band]}</span>
                  <small>Достоверность: {confidenceLabels[row.confidence].toLowerCase()}</small>
                </div>
              </article>
            ))}
          </section>
          <div className="rank-map-column">
            <section id="rank-map" className="panel map-panel">
              <div className="panel-heading"><h2>Карта лидов</h2><span className="muted">{number.format(points?.features.length ?? 0)} на карте</span></div>
              {boundary ? <Suspense fallback={<div className="map-placeholder">Загрузка карты…</div>}>
                <CityMap boundary={boundary} points={points} selected={focused} />
              </Suspense> : <div className="map-placeholder">{mapFailure ? 'Карта недоступна' : 'Загрузка карты…'}</div>}
            </section>
            <details className="panel ranking-tools">
              <summary>Экспорт</summary>
              <ul>
                <li><a href={download('xlsx', 'top', query)}>TOP 100 · XLSX</a></li>
                <li><a href={download('csv', 'top', query)}>TOP 100 · CSV</a></li>
                <li><a href={download('xlsx', 'eligible')}>Все подходящие лиды · XLSX</a></li>
                <li><a href={download('xlsx', 'phones')}>Компании с доступным номером · XLSX</a></li>
              </ul>
              <div className="rank-field"><label htmlFor="export-categories">Категории для XLSX</label>
                <select id="export-categories" multiple size={5} value={selection} onChange={(event) =>
                  setSelection(Array.from(event.target.selectedOptions, (option) => option.value))}>
                  {categories.map((category) => <option key={category} value={category}>{categoryLabel(category)}</option>)}
                </select>
              </div>
              {selection.length > 0 && <a className="text-action" href={download('xlsx', 'categories', categoryExport)}>Скачать выбранные категории</a>}
            </details>
            {audit && <details className="panel ranking-tools">
              <summary>Классификация каталога</summary>
              <dl className="quality-list">
                {Object.entries(kinds).map(([key, label]) => <div key={key}>
                  <dt>{key === 'uncertain' ? <a href="/top/review">{label}</a> : label}</dt><dd>{number.format(audit.counts[key])}</dd>
                </div>)}
              </dl>
            </details>}
          </div>
        </div>
        <footer>
          <p>{base?.items[0] ? `Снимок от ${date.format(new Date(base.items[0].fetched_at))}. ` : ''}Доверие к данным OSM учитывается отдельно от проверки сайта.</p>
          <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors · ODbL 1.0</a>
        </footer>
      </main>
    </>
  )
}
