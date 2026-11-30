export const reviewSections = {
  chain: ['Сетевые организации', '/top/chain'],
  domains: ['Домены на проверке', '/top/domains'],
  manual: ['Ручная квалификация', '/top/review'],
  excluded: ['Исключённые организации', '/top/excluded'],
} as const

export type ReviewSection = keyof typeof reviewSections

export default function LeadSections() {
  return <nav className="lead-sections" aria-label="Разделы проверки лидов">
    {([['Активные лиды', '/top'], ...Object.values(reviewSections)] as const).map(([label, path]) =>
      <a key={path} href={path} aria-current={location.pathname === path ? 'page' : undefined}>{label}</a>)}
  </nav>
}
