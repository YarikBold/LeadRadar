import { useEffect, useState } from 'react'
import { api, categoryLabel, date, number } from '../lipetsk'
import { crmStatuses, domainLabels, phoneLabels, priorityLabels, qualificationLabels, statusLabels, type CRMLead, type Lead } from '../ranking'
import AppHeader from './AppHeader'
import LeadSections, { reviewSections, type ReviewSection } from './LeadSections'

type Entry = Pick<CRMLead, 'business_id' | 'favorite' | 'crm_status' | 'priority' | 'updated_at'> & { name: string | null; category: string | null }

export function CrmDirectory() {
  const [items, setItems] = useState<Entry[]>()
  const [favorite, setFavorite] = useState(false)
  const [status, setStatus] = useState('')
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    void api<{ items: Entry[] }>('/crm', { signal: controller.signal }).then((data) => setItems(data.items))
      .catch(() => { if (!controller.signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [])
  const filtered = items?.filter((item) => (!favorite || item.favorite) && (!status || item.crm_status === status))
  return <><AppHeader /><main className="frame workspace ranking-page">
    <section className="intro"><div><p className="eyebrow">Лид-каталог · Липецк</p><h1>CRM</h1></div><a className="primary" href="/top">К рейтингу</a></section>
    <section className="panel rank-section">
      <div className="rank-directory-filters">
        <label><input type="checkbox" checked={favorite} onChange={(event) => setFavorite(event.target.checked)} /> Только избранные</label>
        <div className="rank-field"><label htmlFor="directory-status">Статус CRM</label>
          <select id="directory-status" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">Все статусы</option>
            {crmStatuses.map((value) => <option key={value} value={value}>{statusLabels[value]}</option>)}
          </select></div>
      </div>
      {failed ? <p role="alert">Не удалось загрузить CRM.</p> : filtered ? (
        filtered.length ? <ul className="history-list directory-list">{filtered.map((item) => <li key={item.business_id}>
          <div><a href={`/top/organization/${item.business_id}`}>{item.favorite ? '★ ' : ''}{item.name ?? 'Архивная запись'}</a>
            <p className="muted">{item.category ? categoryLabel(item.category) : 'Архив'} · {statusLabels[item.crm_status]} · {priorityLabels[item.priority]}</p></div>
          <time dateTime={item.updated_at}>{date.format(new Date(item.updated_at))}</time>
        </li>)}</ul> : <p className="muted">В этой выборке записей нет.</p>
      ) : <p className="muted">Загрузка CRM…</p>}
    </section>
  </main></>
}

type ReviewPage = { items: Lead[]; total: number }
const step = 25

export function ReviewDirectory({ section }: { section: ReviewSection }) {
  const [page, setPage] = useState<ReviewPage>()
  const [offset, setOffset] = useState(0)
  const [attempt, setAttempt] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState<string>()
  const [decision, setDecision] = useState('UNCERTAIN')
  const [reason, setReason] = useState('')
  const [source, setSource] = useState('')
  const [busy, setBusy] = useState(false)
  const domainQueue = section === 'chain' || section === 'domains'

  useEffect(() => {
    const controller = new AbortController()
    void api<ReviewPage>(`/top/queues/${section}?offset=${offset}&limit=${step}`, { signal: controller.signal }).then((data) => {
      if (controller.signal.aborted) return
      if (!data.items.length && offset > 0) setOffset(Math.max(0, offset - step))
      else setPage(data)
    }).catch(() => { if (!controller.signal.aborted) setError('Не удалось загрузить очередь.') })
    return () => controller.abort()
  }, [section, offset, attempt])

  async function save(row: Lead) {
    setBusy(true); setError(''); setNotice('')
    try {
      await api(`/organizations/${row.business_id}/${domainQueue ? 'domain-review' : 'qualification'}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision, reason: reason.trim(), source_url: source.trim() || null }),
      })
      setNotice(decision === 'COMMERCIAL' ? 'Коммерческий статус подтверждён. Карточка возвращается в подбор при выполнении условий лидов.' : 'Решение сохранено.')
      setEditing(undefined)
      setAttempt((value) => value + 1)
    } catch { setError('Не удалось сохранить решение. Проверьте основание и ссылку.') }
    finally { setBusy(false) }
  }

  return <><AppHeader /><main className="frame workspace ranking-page">
    <section className="intro"><div><p className="eyebrow">Проверка лидов · Липецк</p><h1>{reviewSections[section][0]}</h1></div></section>
    <LeadSections />
    <section className="panel rank-section">
      {error && <p role="alert" className="feedback">{error}</p>}
      {notice && <p role="status" className="feedback">{notice}</p>}
      {page ? <>
        <p className="muted">{number.format(page.total)} организаций</p>
        <ul className="history-list lead-review-list">{page.items.map((row) => <li key={row.business_id}>
          <div>
            <a href={`/top/organization/${row.business_id}`}><strong>{row.name}</strong></a>
            <p className="muted">{row.address} · {categoryLabel(row.category)}</p>
            <p>{row.domain_status ? domainLabels[row.domain_status] : qualificationLabels[row.qualification_type]}</p>
            {row.observed_candidate_url && <p className="muted">Последний проверенный URL · {row.observed_candidate_url}</p>}
            <p>{row.review_reason}{row.domain_source_url && <> · <a href={row.domain_source_url} rel="noreferrer" target="_blank">Источник</a></>}</p>
            <p>{row.phone ? <a href={`tel:${row.phone}`}>{row.phone}</a> : phoneLabels[row.phone_status]}</p>
          </div>
          {(section === 'manual' || domainQueue) && (editing === row.business_id ? <form className="lead-review-form" onSubmit={(event) => { event.preventDefault(); void save(row) }}>
            <div className="rank-field"><label htmlFor="qualification-decision">Решение</label>
              <select id="qualification-decision" value={decision} onChange={(event) => setDecision(event.target.value)}>
                {domainQueue ? <>
                  <option value="CHAIN_WEBSITE_REVIEW">Оставить в очереди сетей</option>
                  <option value="UNVERIFIED">Оставить домен на проверке</option>
                  <option value="CONFIRMED">Подтвердить собственный сайт</option>
                  <option value="CLEARED">Снять вопрос по кандидату</option>
                </> : <>
                <option value="COMMERCIAL">Коммерческая · вернуть в подбор</option>
                <option value="PUBLIC_INSTITUTION">Государственная или муниципальная</option>
                <option value="UNCERTAIN">Оставить на проверке</option>
                </>}
              </select></div>
            <div className="rank-field"><label htmlFor="qualification-reason">Основание решения</label>
              <textarea id="qualification-reason" required maxLength={2000} value={reason} onChange={(event) => setReason(event.target.value)} /></div>
            <div className="rank-field"><label htmlFor="qualification-source">Ссылка на источник</label>
              <input id="qualification-source" type="url" required={decision === 'CONFIRMED' || decision === 'CHAIN_WEBSITE_REVIEW'} maxLength={2048} value={source} onChange={(event) => setSource(event.target.value)} /></div>
            <button type="submit" className="primary" disabled={busy || !reason.trim()}>Сохранить решение</button>
            <button type="button" className="text-action" disabled={busy} onClick={() => setEditing(undefined)}>Отмена</button>
          </form> : <button type="button" className="secondary" disabled={busy} onClick={() => {
            setEditing(row.business_id); setDecision(domainQueue ? row.domain_status ?? 'UNVERIFIED' : 'UNCERTAIN'); setReason(''); setSource(row.domain_source_url ?? ''); setNotice(''); setError('')
          }}>{domainQueue ? 'Решение по домену' : 'Квалифицировать'}</button>)}
        </li>)}</ul>
        {page.total === 0 && <p>Очередь пуста.</p>}
        {page.total > step && <div className="pagination">
          <button type="button" disabled={!offset || busy} onClick={() => { setEditing(undefined); setPage(undefined); setOffset(offset - step) }}>Назад</button>
          <button type="button" disabled={offset + step >= page.total || busy} onClick={() => { setEditing(undefined); setPage(undefined); setOffset(offset + step) }}>Далее</button>
        </div>}
      </> : !error && <p className="muted">Загрузка…</p>}
    </section>
    <footer><a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors · ODbL 1.0</a></footer>
  </main></>
}
