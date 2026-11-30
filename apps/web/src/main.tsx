import { useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import LeadCard from './components/LeadCard'
import { CrmDirectory, ReviewDirectory } from './components/LeadDirectories'
import { reviewSections, type ReviewSection } from './components/LeadSections'
import TopLeads from './components/TopLeads'
import Explorer from './components/Explorer'
import './styles.css'

type CheckStatus = 'ok' | 'unavailable'
type Readiness = { checks: { postgis: CheckStatus; redis: CheckStatus } }

const services = [
  ['postgis', 'PostgreSQL / PostGIS'],
  ['redis', 'Redis'],
] as const

const labels = {
  ok: 'Доступен',
  unavailable: 'Недоступен',
} satisfies Record<CheckStatus, string>

function StatusPage() {
  const [report, setReport] = useState<Readiness>()
  const [pending, setPending] = useState(true)
  const [failed, setFailed] = useState(false)

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setPending(true)
    setFailed(false)
    try {
      const timeout = AbortSignal.timeout(5000)
      const response = await fetch('/ready', {
        cache: 'no-store',
        signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      })
      if (!response.ok && response.status !== 503) {
        throw new Error('Readiness endpoint unavailable')
      }
      const result: Readiness = await response.json()
      if (!services.every(([key]) => Object.hasOwn(labels, result.checks?.[key]))) {
        throw new Error('Unexpected readiness report')
      }
      setReport(result)
    } catch {
      if (!signal?.aborted) {
        setReport(undefined)
        setFailed(true)
      }
    } finally {
      if (!signal?.aborted) setPending(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void refresh(controller.signal)
    return () => controller.abort()
  }, [refresh])

  return (
    <main className="status-page">
      <a href="/">← Поиск по Липецку</a>
      <p className="brand">LeadRadar RU</p>
      <h1>Состояние системы</h1>
      <section aria-busy={pending} aria-live="polite">
        <dl>
          {services.map(([key, label]) => {
            const status = report?.checks[key]
            return (
              <div className="row" key={key}>
                <dt>{label}</dt>
                <dd className={status}>{status ? labels[status] : '—'}</dd>
              </div>
            )
          })}
        </dl>
        {failed && <p role="alert">Не удалось получить состояние от API.</p>}
      </section>
      <button type="button" disabled={pending} onClick={() => void refresh()}>
        {pending ? 'Проверяем…' : 'Проверить снова'}
      </button>
    </main>
  )
}

const path = window.location.pathname.replace(/\/$/, '') || '/'
const organization = path.match(/^\/top\/organization\/([0-9a-f-]{36})$/i)
let page = <Explorer />
if (path === '/status') {
  document.title = 'LeadRadar RU · Состояние системы'
  page = <StatusPage />
} else if (organization) {
  document.title = 'LeadRadar RU · Карточка'
  page = <LeadCard id={organization[1]} />
} else if (path === '/crm') {
  document.title = 'LeadRadar RU · CRM'
  page = <CrmDirectory />
} else if (Object.values(reviewSections).some(([, url]) => path === url)) {
  const section = (Object.keys(reviewSections) as ReviewSection[]).find((key) => reviewSections[key][1] === path)!
  document.title = `LeadRadar RU · ${reviewSections[section][0]}`
  page = <ReviewDirectory section={section} />
} else if (path === '/top') {
  document.title = 'LeadRadar RU · TOP 100'
  page = <TopLeads />
}
createRoot(document.getElementById('root')!).render(page)
