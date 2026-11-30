import { useEffect, useState } from 'react'
import { api, categoryLabel, date, number } from '../lipetsk'
import {
  confidenceLabels, crmStatuses, domainLabels, phoneAuditLabels, phoneLabels, priorities, priorityLabels, qualificationLabels, saveLead, statusLabels, verificationStatuses,
  type CRMForm, type CRMLead, type Lead, type ReviewHistory,
} from '../ranking'
import AppHeader from './AppHeader'
import WebsitePanel from './WebsitePanel'

const scoreLabels: Record<string, string> = {
  phone: 'Телефон', address: 'Полный адрес', commercial: 'Коммерческая категория',
  website: 'Сигнал OSM о сайте', completeness: 'Полнота карточки',
  additional_contact: 'Дополнительная связь', category_priority: 'Приоритет категории',
  freshness: 'Актуальность',
}

function localDate(value: string | null) {
  if (!value) return ''
  const instant = new Date(value)
  return new Date(instant.getTime() - instant.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export default function LeadCard({ id }: { id: string }) {
  const [detail, setDetail] = useState<{ business: Lead | null; crm: CRMLead | null; history: ReviewHistory }>()
  const [form, setForm] = useState<CRMForm>()
  const [status, setStatus] = useState<Lead['verification_status']>('NEEDS_REVIEW')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    void api<{ business: Lead | null; crm: CRMLead | null; history: ReviewHistory }>(`/organizations/${id}`, { signal: controller.signal }).then((data) => {
      if (controller.signal.aborted) return
      setDetail(data)
      if (data.crm) setForm(data.crm)
    }).catch(() => { if (!controller.signal.aborted) setError('Карточка недоступна.') })
    return () => controller.abort()
  }, [id])

  async function persist(value: Partial<CRMForm>, favorite = false) {
    setBusy(true); setError(''); setNotice('')
    try {
      const current = await saveLead(id, value)
      setDetail((existing) => existing && { ...existing, crm: current })
      setForm((draft) => favorite && draft ? { ...draft, favorite: current.favorite } : current)
      setNotice(favorite ? 'Избранное обновлено.' : 'Изменения сохранены.')
    } catch { setError('Не удалось сохранить изменения.') }
    finally { setBusy(false) }
  }

  async function review() {
    setBusy(true); setError(''); setNotice('')
    try {
      const current = await api<CRMLead>(`/crm/${id}/website-checks`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, reason: reason.trim() }),
      })
      setDetail((existing) => existing && { ...existing, crm: current })
      setForm((draft) => draft ?? current)
      setReason('')
      setNotice('Результат проверки записан.')
    } catch { setError('Не удалось записать проверку.') }
    finally { setBusy(false) }
  }

  const business = detail?.business
  const crm = detail?.crm
  return (
    <>
      <AppHeader />
      <main className="frame workspace ranking-page">
        <p className="rank-back"><a href="/top">← К рейтингу</a> · <a href="/crm">Все записи CRM</a></p>
        <section className="intro">
          <div><p className="eyebrow">Карточка организации</p><h1>{business?.name ?? (detail ? 'Архивная запись CRM' : 'Организация')}</h1></div>
          {detail && <button className="primary" type="button" disabled={busy} onClick={() => void persist({ favorite: !crm?.favorite }, true)}>
            {crm?.favorite ? '★ Убрать из избранного' : '☆ В избранное'}
          </button>}
        </section>
        {error && <p className="feedback" role="alert">{error}</p>}
        {notice && <p className="feedback" role="status">{notice}</p>}
        {business && <div className="ranking-grid detail-grid">
          <section className="panel rank-section">
            <h2>Сведения из OSM</h2>
            <dl className="quality-list">
              <div><dt>Категория</dt><dd>{categoryLabel(business.category)}</dd></div>
              <div><dt>Адрес</dt><dd>{business.address ?? '—'}</dd></div>
              <div><dt>Округ</dt><dd>{business.district ?? '—'}</dd></div>
              <div><dt>Телефон</dt><dd>{business.phone ? <a href={`tel:${business.phone}`}>{business.phone}</a> : phoneLabels[business.phone_status]}</dd></div>
              {business.phone_audit_outcome && <div><dt>Аудит телефонных тегов</dt><dd>
                {phoneAuditLabels[business.phone_audit_outcome]}
                <small>{[...new Set(business.phone_audit?.flatMap((record) => Object.keys(record.keys)) ?? [])].join(', ') || '—'}{business.phone_audit_at && ` · ${date.format(new Date(business.phone_audit_at))}`}</small>
              </dd></div>}
              {business.phone_source_url && business.phone_collected_at && <div><dt>Сверка номера</dt><dd>
                <a href={business.phone_source_url}>OSM</a> · {date.format(new Date(business.phone_collected_at))}<small>Дозвон не проверен</small>
              </dd></div>}
              <div><dt>Координаты</dt><dd>{business.lat.toFixed(5)}, {business.lon.toFixed(5)}</dd></div>
              <div><dt>Источник</dt><dd><a href={business.source_url}>{business.source}</a></dd></div>
              <div><dt>Дата снимка</dt><dd>{date.format(new Date(business.fetched_at))}</dd></div>
              <div><dt>Сайт в OSM</dt><dd>{business.website_status === 'NOT_TAGGED_IN_OSM' ? 'Не указан' : 'Указан'}</dd></div>
              <div><dt>Статус проверки</dt><dd>{statusLabels[crm?.verification_status ?? business.verification_status]}</dd></div>
            </dl>
          </section>
          <section className="panel rank-section">
            <h2>Lead Fit Score · {number.format(business.score)}</h2>
            <p className="muted">Предварительная оценка соответствия по рубрике и качеству карточки.</p>
            <dl className="quality-list">
              <div><dt>Контактная доступность</dt><dd>{phoneLabels[business.phone_status]}</dd></div>
              <div><dt>Тип организации</dt><dd>{qualificationLabels[business.qualification_type]}</dd></div>
              <div><dt>Собственный сайт</dt><dd>{business.own_website_confirmed ? 'Подтверждён' : 'Не подтверждён'}</dd></div>
              {business.domain_status && <div><dt>Проверка домена</dt><dd>{domainLabels[business.domain_status]}</dd></div>}
              <div><dt>Основание статуса</dt><dd>{business.review_reason}</dd></div>
            </dl>
            <p className="muted">Достоверность: {confidenceLabels[business.confidence].toLowerCase()} · {date.format(new Date(business.calculated_at))}</p>
            <dl className="quality-list">
              {Object.entries(scoreLabels).map(([key, title]) => {
                const entry = business.score_breakdown[key]
                return entry && <div key={key}><dt>{title}<small>{entry.reason}</small></dt><dd>{entry.points}/{entry.maximum}</dd></div>
              })}
            </dl>
          </section>
        </div>}
        {detail && (detail.history.scores.length > 0 || detail.history.decisions.length > 0) && <details className="panel ranking-tools">
          <summary>История оценок и решений</summary>
          <ul className="history-list website-history">
            {detail.history.scores.map((entry, index) => <li key={`${entry.model_revision}-${entry.recorded_at}-${index}`}>
              <strong>Lead Fit Score {entry.score} · версия {entry.model_revision}</strong>
              <span>{entry.origin === 'EXCEL_AUDIT' ? 'Из Excel-аудита' : date.format(new Date(entry.calculated_at ?? entry.recorded_at))}</span>
            </li>)}
            {detail.history.decisions.map((entry) => <li key={entry.id}>
              <time dateTime={entry.created_at}>{date.format(new Date(entry.created_at))}</time>
              <div><strong>{entry.kind === 'WEBSITE' ? domainLabels[entry.decision] : qualificationLabels[entry.decision]}</strong>
                <p>{entry.reason}{entry.source_url && <> · <a href={entry.source_url} rel="noreferrer" target="_blank">Источник</a></>}</p></div>
            </li>)}
          </ul>
        </details>}
        {business && <WebsitePanel id={id} />}
        {detail && <section id="crm" className="panel rank-section">
          <div className="filter-head">
            <h2>CRM</h2>
            {!crm && <button type="button" className="primary" disabled={busy} onClick={() => void persist({})}>Добавить в CRM</button>}
          </div>
          {form && <form className="crm-form" onSubmit={(event) => {
            event.preventDefault()
            const { crm_status, priority, notes, favorite, last_contacted_at, rejection_reason } = form
            void persist({ crm_status, priority, notes, favorite, last_contacted_at, rejection_reason })
          }}>
            <div className="rank-field"><label htmlFor="crm-status">Статус CRM</label>
              <select id="crm-status" value={form.crm_status} onChange={(event) => setForm({ ...form, crm_status: event.target.value as CRMForm['crm_status'] })}>
                {crmStatuses.map((value) => <option value={value} key={value}>{statusLabels[value]}</option>)}
              </select></div>
            <div className="rank-field"><label htmlFor="priority">Ручной приоритет</label>
              <select id="priority" value={form.priority} onChange={(event) => setForm({ ...form, priority: event.target.value as CRMForm['priority'] })}>
                {priorities.map((value) => <option value={value} key={value}>{priorityLabels[value]}</option>)}
              </select></div>
            <div className="rank-field"><label htmlFor="contacted">Последний контакт</label>
              <input id="contacted" type="datetime-local" value={localDate(form.last_contacted_at)} onChange={(event) =>
                setForm({ ...form, last_contacted_at: event.target.value ? new Date(event.target.value).toISOString() : null })} /></div>
            <div className="rank-field"><label htmlFor="rejection">Причина отказа</label>
              <input id="rejection" maxLength={2000} value={form.rejection_reason ?? ''} onChange={(event) => setForm({ ...form, rejection_reason: event.target.value || null })} /></div>
            <div className="rank-field wide"><label htmlFor="notes">Заметки</label>
              <textarea id="notes" rows={4} maxLength={12000} value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} /></div>
            <button type="submit" className="primary" disabled={busy}>Сохранить CRM</button>
          </form>}
          <h3>Ручная проверка сайта</h3>
          <form className="crm-review" onSubmit={(event) => { event.preventDefault(); void review() }}>
            <div className="rank-field"><label htmlFor="review-status">Результат проверки</label>
              <select id="review-status" value={status} onChange={(event) => setStatus(event.target.value as typeof status)}>
                {verificationStatuses.map((value) => <option value={value} key={value}>{statusLabels[value]}</option>)}
              </select></div>
            <div className="rank-field"><label htmlFor="review-reason">Основание</label>
              <input id="review-reason" required maxLength={2000} value={reason} onChange={(event) => setReason(event.target.value)} /></div>
            <button type="submit" className="primary" disabled={busy || !reason.trim()}>Записать проверку</button>
          </form>
          {crm?.last_checked_at && <p className="muted">Последняя проверка {date.format(new Date(crm.last_checked_at))}</p>}
          {crm && <div className="crm-timelines">
            <History title="История проверок" entries={crm.activity.filter((entry) => entry.action === 'WEBSITE_REVIEW')} />
            <History title="История изменений" entries={crm.activity.filter((entry) => entry.action !== 'WEBSITE_REVIEW')} />
          </div>}
        </section>}
        <footer><a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors · ODbL 1.0</a></footer>
      </main>
    </>
  )
}

function History({ title, entries }: { title: string; entries: CRMLead['activity'] }) {
  return <section><h3>{title}</h3>
    {entries.length ? <ul className="history-list">{entries.map((entry) => <li key={entry.id}>
      <time dateTime={entry.created_at}>{date.format(new Date(entry.created_at))}</time>
      <span>{entry.description}</span>
    </li>)}</ul> : <p className="muted">Записей пока нет.</p>}
  </section>
}
