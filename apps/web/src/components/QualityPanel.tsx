import { useEffect, useState } from 'react'
import { api, categoryLabel, emptyFilters, number, type Filters, type Summary } from '../lipetsk'

const intersections = [
  ['no_site_with_phone', 'Без сайта в OSM, есть телефонный тег', { website_status: 'NOT_TAGGED_IN_OSM', has_phone: true }],
  ['no_site_without_phone', 'Без сайта в OSM, без телефонного тега', { website_status: 'NOT_TAGGED_IN_OSM', without_phone: true }],
  ['no_site_with_address', 'Без сайта в OSM, есть адрес', { website_status: 'NOT_TAGGED_IN_OSM', has_address: true }],
  ['no_site_with_phone_and_address', 'Без сайта в OSM, есть телефонный тег и адрес', { website_status: 'NOT_TAGGED_IN_OSM', has_phone: true, has_address: true }],
  ['site_with_phone', 'С сайтом в OSM, есть телефонный тег', { website_status: 'TAGGED_IN_OSM', has_phone: true }],
] as const satisfies readonly (readonly [string, string, Partial<Filters>])[]

const qualityChecks = [
  ['empty_names', 'Пустые названия'],
  ['suspicious_names', 'Подозрительные названия'],
  ['invalid_coordinates', 'Некорректные координаты'],
  ['inconsistent_categories', 'Несогласованные категории'],
  ['generic_categories', 'Слишком общие категории'],
  ['public_or_community_categories', 'Государственные и общественные категории на проверку'],
  ['missing_addresses', 'Без адреса'],
  ['incomplete_addresses', 'Неполные адреса'],
] as const

type OsmKind = 'node' | 'way' | 'relation'
type Audit = {
  summary: Summary
  counts: Record<typeof intersections[number][0] | typeof qualityChecks[number][0]
    | 'potential_leads' | 'no_site_with_phone_and_complete_address', number>
  duplicate_groups: {
    member_type: OsmKind; member_id: number; canonical_type: OsmKind; canonical_osm_id: number
    name: string; address: string | null; distance_m: number
  }[]
  duplicate_candidates: {
    left_type: OsmKind; left_id: number; right_type: OsmKind; right_id: number
    name: string; left_address: string | null; right_address: string | null; distance_m: number
  }[]
  examples: {
    osm_type: OsmKind; osm_id: number; name: string; category: string; district: string | null; address: string
  }[]
  lead_districts: { district: string | null; count: number }[]
}

function OsmLink({ kind, id }: { kind: OsmKind; id: number }) {
  return <a href={`https://www.openstreetmap.org/${kind}/${id}`} target="_blank" rel="noreferrer">{kind}/{id}</a>
}

export default function QualityPanel({ snapshotDate, onFilter }: {
  snapshotDate?: string | null
  onFilter: (filters: Filters) => void
}) {
  const [audit, setAudit] = useState<Audit>()
  const [failed, setFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!snapshotDate) return
    const controller = new AbortController()
    void api<Audit>('/quality', { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) {
          setAudit(data)
          setFailed(false)
        }
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [snapshotDate, attempt])

  if (!snapshotDate) return null
  const current = audit?.summary.snapshot?.refreshed_at === snapshotDate ? audit : undefined
  const phones = current?.summary.snapshot?.phone_quality

  return (
    <section className="panel quality-panel" aria-labelledby="quality-heading">
      <div className="quality-head">
        <div>
          <h2 id="quality-heading">Аудит данных и лиды</h2>
          <p className="muted">У кандидатов есть телефонный тег и полный адрес в OSM, а запись проходит проверки качества. Сайт в OSM не указан.</p>
        </div>
        {current && (
          <button type="button" className="primary" onClick={() => onFilter({ ...emptyFilters, potential_lead: true })}>
            Показать кандидатов · {number.format(current.counts.potential_leads)}
          </button>
        )}
      </div>
      {failed ? <p className="muted" role="alert">Не удалось загрузить аудит.{' '}
        <button type="button" className="text-action" onClick={() => { setFailed(false); setAttempt(attempt + 1) }}>Повторить</button>
      </p> : current ? (
        <details className="quality-details">
          <summary>Открыть отчёт</summary>
          <div className="quality-grid">
            <div>
              <h3>Пересечения</h3>
              {intersections.map(([key, label, selection]) => (
                <button type="button" className="breakdown-item" key={key}
                  onClick={() => onFilter({ ...emptyFilters, ...selection })}>
                  <span>{label}</span><strong>{number.format(current.counts[key])}</strong>
                </button>
              ))}
              <dl className="quality-list">
                <div><dt>Без сайта в OSM, есть телефонный тег и полный адрес</dt><dd>{number.format(current.counts.no_site_with_phone_and_complete_address)}</dd></div>
              </dl>
              <h3>Кандидаты по округам</h3>
              <dl className="quality-list">
                {current.summary.districts.map(({ district }) => (
                  <div key={district ?? 'unknown'}>
                    <dt>{district ?? 'Округ не определён'}</dt>
                    <dd>{number.format(current.lead_districts.find((item) => item.district === district)?.count ?? 0)}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <div>
              <h3>Проверки качества</h3>
              <dl className="quality-list">
                {qualityChecks.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{number.format(current.counts[key])}</dd></div>)}
                <div><dt>Связи дублей в снимке</dt><dd>{current.duplicate_groups.length}</dd></div>
                <div><dt>Пары разных типов на проверку</dt><dd>{current.duplicate_candidates.length}</dd></div>
                {phones && <>
                  <div><dt>Повторяющиеся нормализованные номера</dt><dd>{number.format(phones.repeated_numbers)}</dd></div>
                  <div><dt>Организации с повторяющимся номером</dt><dd>{number.format(phones.organizations_with_repeated_phone)}</dd></div>
                  <div><dt>Значение телефонного тега не распознано</dt><dd>{number.format(phones.without_normalized_phone)}</dd></div>
                </>}
              </dl>
              {!phones && <p className="muted">Повторы телефонов для этого снимка ещё не рассчитаны.</p>}
            </div>
          </div>
          {(current.duplicate_groups.length > 0 || current.duplicate_candidates.length > 0) && (
            <details className="quality-details">
              <summary>Связи и кандидаты в дубли</summary>
              <ul className="quality-examples">
                {current.duplicate_groups.map((item) => (
                  <li key={`${item.member_type}/${item.member_id}`}>
                    {item.name} · связь в снимке · <OsmLink kind={item.member_type} id={item.member_id} />{' и '}
                    <OsmLink kind={item.canonical_type} id={item.canonical_osm_id} /> · {number.format(item.distance_m)} м
                  </li>
                ))}
                {current.duplicate_candidates.map((item) => (
                  <li key={`${item.left_id}/${item.left_type}-${item.right_id}/${item.right_type}`}>
                    {item.name} · на проверку · <OsmLink kind={item.left_type} id={item.left_id} />{' и '}
                    <OsmLink kind={item.right_type} id={item.right_id} /> · {number.format(item.distance_m)} м
                  </li>
                ))}
              </ul>
            </details>
          )}
          {current.examples.length > 0 && <>
            <h3>Примеры кандидатов</h3>
            <ul className="quality-examples">
              {current.examples.map((item) => (
                <li key={`${item.osm_type}/${item.osm_id}`}>
                  {item.name} · {categoryLabel(item.category)} · {item.address} · <OsmLink kind={item.osm_type} id={item.osm_id} />
                </li>
              ))}
            </ul>
          </>}
        </details>
      ) : <p className="muted" role="status">Загрузка аудита…</p>}
    </section>
  )
}
