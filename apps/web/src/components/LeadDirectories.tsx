import { useEffect, useState } from 'react'
import { api, categoryLabel, date, number } from '../lipetsk'
import { crmStatuses, priorityLabels, statusLabels, type CRMLead } from '../ranking'
import AppHeader from './AppHeader'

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

type ReviewPage = { items: { business_id: string; name: string; category: string; reason: string }[]; total: number }

export function QualificationReview() {
  const [page, setPage] = useState<ReviewPage>()
  const [offset, setOffset] = useState(0)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    void api<ReviewPage>(`/top/qualification?offset=${offset}`, { signal: controller.signal }).then(setPage)
      .catch(() => { if (!controller.signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [offset])
  return <><AppHeader /><main className="frame workspace ranking-page">
    <section className="intro"><div><p className="eyebrow">Классификация · Липецк</p><h1>Ручная проверка</h1></div><a className="primary" href="/top">К рейтингу</a></section>
    <section className="panel rank-section">
      {failed ? <p role="alert">Не удалось загрузить выборку.</p> : page ? <>
        <p className="muted">{number.format(page.total)} записей с неоднозначной классификацией</p>
        <ul className="history-list">{page.items.map((row) => <li key={row.business_id}>
          <div><a href={`/top/organization/${row.business_id}`}>{row.name}</a><p className="muted">{categoryLabel(row.category)}</p></div>
          <span>{row.reason}</span>
        </li>)}</ul>
        <div className="pagination">
          <button type="button" disabled={!offset} onClick={() => { setPage(undefined); setOffset(offset - 25) }}>Назад</button>
          <button type="button" disabled={offset + 25 >= page.total} onClick={() => { setPage(undefined); setOffset(offset + 25) }}>Далее</button>
        </div>
      </> : <p className="muted">Загрузка…</p>}
    </section>
  </main></>
}
