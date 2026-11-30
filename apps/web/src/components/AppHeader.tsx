export default function AppHeader() {
  const path = location.pathname
  return (
    <header className="site-header">
      <div className="frame toolbar">
        <a className="wordmark" href="/"><span className="brand-icon" aria-hidden="true" />LeadRadar <span>RU</span></a>
        <nav className="main-nav" aria-label="Основное меню">
          <a href="/" aria-current={path === '/' ? 'page' : undefined}>Липецк</a>
          <a href="/top" aria-current={path.startsWith('/top') ? 'page' : undefined}>TOP 100</a>
          <a href="/crm" aria-current={path === '/crm' ? 'page' : undefined}>CRM</a>
          <a href="/status" className="diagnostic-link" aria-current={path === '/status' ? 'page' : undefined}>Состояние системы</a>
        </nav>
      </div>
    </header>
  )
}
