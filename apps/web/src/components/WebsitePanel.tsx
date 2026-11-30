import { useEffect, useState } from 'react'
import { api, date } from '../lipetsk'

const kinds: Record<string, string> = {
  SOCIAL: 'Социальная сеть', DIRECTORY: 'Справочник или площадка',
  HOSTED_BUSINESS_PAGE: 'Страница на чужом домене', OWN_DOMAIN_CANDIDATE: 'Кандидат на официальный сайт',
  UNKNOWN: 'Тип неизвестен',
}
const outcomes: Record<string, string> = {
  NO_CANDIDATE: 'Адрес сайта не обнаружен в проверенном источнике', REACHABLE: 'Страница ответила',
  HTTP_ERROR: 'Сайт вернул ошибку HTTP', BLOCKED: 'Адрес заблокирован правилами проверки',
  UNAVAILABLE_FROM_CHECKER: 'Нет ответа из среды проверки', NOT_PROBED: 'Доступность не проверялась',
}

type Observation = {
  id: string; method: string; source_url: string | null; candidate_url: string | null
  final_url: string | null; site_kind: string; access_status: string; http_status: number | null
  checked_at: string; evidence: { name_match?: boolean; address_match?: boolean; note?: string }
}

export default function WebsitePanel({ id }: { id: string }) {
  const [items, setItems] = useState<Observation[]>([])
  const [candidate, setCandidate] = useState('')
  const [source, setSource] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const endpoint = `/organizations/${id}/website-checks`

  useEffect(() => {
    const controller = new AbortController()
    void api<{ items: Observation[] }>(endpoint, { signal: controller.signal }).then((result) => {
      setItems(result.items)
    }).catch(() => { if (!controller.signal.aborted) setError('История проверки недоступна.') })
    return () => controller.abort()
  }, [endpoint])

  async function check(method: 'OSM' | 'OPERATOR') {
    setBusy(true)
    setError('')
    try {
      const item = await api<Observation>(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(method === 'OSM' ? { method } : {
          method: source.trim() ? 'PUBLIC_SEARCH' : method, candidate_url: candidate.trim(), source_url: source.trim() || null,
        }),
      })
      setItems((previous) => [item, ...previous.filter((other) => other.id !== item.id)])
    } catch { setError('Не удалось выполнить проверку. Проверьте адреса и повторите попытку.') }
    finally { setBusy(false) }
  }

  return <section className="panel rank-section" aria-labelledby="website-title">
    <div className="filter-head"><h2 id="website-title">Проверка сайта</h2>
      <button type="button" className="secondary" disabled={busy} onClick={() => void check('OSM')}>Проверить данные OSM</button>
    </div>
    <p className="muted">Укажите адрес из открытого источника. Принадлежность домена можно подтвердить вручную в CRM.</p>
    <form className="crm-review" onSubmit={(event) => { event.preventDefault(); void check('OPERATOR') }}>
      <div className="rank-field"><label htmlFor="candidate-url">Адрес сайта</label>
        <input id="candidate-url" type="url" maxLength={2048} required value={candidate} onChange={(event) => setCandidate(event.target.value)} /></div>
      <div className="rank-field"><label htmlFor="evidence-url">Ссылка на источник</label>
        <input id="evidence-url" type="url" maxLength={2048} value={source} onChange={(event) => setSource(event.target.value)} /></div>
      <button type="submit" className="primary" disabled={busy}>Проверить адрес</button>
    </form>
    {busy && <p role="status">Проверка выполняется…</p>}
    {error && <p role="alert" className="feedback">{error}</p>}
    {items.length > 0 && <ul className="history-list website-history">{items.map((item) => <li key={item.id}>
      <time dateTime={item.checked_at}>{date.format(new Date(item.checked_at))}</time>
      <div><strong>{outcomes[item.access_status] ?? item.access_status}{item.http_status !== null && ` · HTTP ${item.http_status}`}</strong>
        <p>{item.site_kind !== 'UNKNOWN' && `${kinds[item.site_kind] ?? item.site_kind} · `}
          {item.method === 'OSM' ? 'OpenStreetMap' : item.method === 'PUBLIC_SEARCH' ? 'Открытый источник' : 'Проверка оператора'}</p>
        {item.evidence.note && <p>{item.evidence.note}</p>}
        {(item.evidence.name_match || item.evidence.address_match) && <p>Совпадение на странице {item.evidence.name_match ? 'названия' : ''}{item.evidence.name_match && item.evidence.address_match ? ' и ' : ''}{item.evidence.address_match ? 'адреса' : ''}.</p>}
        {item.final_url && item.access_status !== 'BLOCKED' && <p>{item.final_url}</p>}
        {item.source_url && <a href={item.source_url} target="_blank" rel="noreferrer">Источник</a>}
      </div>
    </li>)}</ul>}
  </section>
}
