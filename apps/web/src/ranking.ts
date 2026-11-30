import { api, type WebsiteStatus } from './lipetsk'

export const crmStatuses = ['NEW', 'REVIEW', 'HIGH_PRIORITY', 'IN_PROGRESS', 'CONTACTED', 'NEGOTIATION', 'CLIENT', 'REJECTED', 'DO_NOT_CONTACT'] as const
export const priorities = ['LOW', 'NORMAL', 'HIGH', 'URGENT'] as const
export const verificationStatuses = ['UNCHECKED', 'SITE_FOUND', 'NOT_DISCOVERED', 'NEEDS_REVIEW', 'MANUAL_NO_SITE', 'CONFLICT'] as const

export const statusLabels = {
  NEW: 'Новый', REVIEW: 'На проверке', HIGH_PRIORITY: 'Высокий приоритет', IN_PROGRESS: 'В работе',
  CONTACTED: 'Связались', NEGOTIATION: 'Переговоры', CLIENT: 'Клиент',
  REJECTED: 'Отказ', DO_NOT_CONTACT: 'Не связываться',
  UNCHECKED: 'Нет ручного заключения', SITE_FOUND: 'Сайт подтверждён', NOT_DISCOVERED: 'Сайт не найден в проверенных источниках',
  NEEDS_REVIEW: 'Требуется проверка', MANUAL_NO_SITE: 'Вручную отмечено отсутствие сайта', CONFLICT: 'Данные противоречат друг другу',
} as const

export const priorityLabels = { LOW: 'Низкий', NORMAL: 'Обычный', HIGH: 'Высокий', URGENT: 'Срочный' } as const
export const confidenceLabels = { LOW: 'Низкая', MEDIUM: 'Средняя', HIGH: 'Высокая' } as const

export const phoneLabels = {
  PHONE_VALUE_PRESENT: 'Номер сверён по OSM',
  PHONE_TAG_WITHOUT_VALUE: 'Тег телефона без доступного номера',
  NO_PHONE: 'Телефон не указан',
} as const
export const phoneAuditLabels: Record<string, string> = {
  APPROVED_FIXED: 'В OSM есть фиксированный или бесплатный номер. Значение доступно для проверенной коммерческой выборки.',
  MOBILE_RESTRICTED: 'Номер в OSM ограничен политикой хранения мобильных контактов.',
  INVALID_FORMAT: 'Значение в OSM не прошло проверку формата номера.',
  NO_TAG: 'Телефонные ключи в проверенной записи OSM отсутствуют.',
}
export const domainLabels: Record<string, string> = {
  CHAIN_WEBSITE_REVIEW: 'Домен сети подтверждён, филиал на проверке',
  UNVERIFIED: 'Принадлежность домена не подтверждена',
  CONFIRMED: 'Официальный домен подтверждён',
  CLEARED: 'Кандидат исключён из проверки',
}
export const qualificationLabels: Record<string, string> = {
  COMMERCIAL: 'Коммерческая организация', PUBLIC_INSTITUTION: 'Государственная или муниципальная организация',
  NON_COMMERCIAL: 'Некоммерческий объект', UNCERTAIN: 'Требуется ручная квалификация',
}

export type ReviewHistory = {
  scores: { model_revision: number; score: number; origin: string; calculated_at: string | null; recorded_at: string }[]
  decisions: { id: string; kind: string; decision: string; reason: string; source_url: string | null; created_at: string }[]
}

export type Lead = {
  business_id: string
  name: string
  category: string
  categories: string[]
  district: string | null
  address: string | null
  phone: string | null
  phone_status: keyof typeof phoneLabels
  phone_audit_outcome: string | null
  phone_audit_at: string | null
  phone_audit: { osm_type: string; osm_id: number; version?: number; keys: Record<string, boolean> }[] | null
  phone_tag_keys: string[] | null
  review_reason: string
  domain_status: string | null
  domain_source_url: string | null
  observed_candidate_url: string | null
  own_website_confirmed: boolean
  phone_source_url: string | null
  phone_collected_at: string | null
  osm_id: number
  osm_type: 'node' | 'way' | 'relation'
  lat: number
  lon: number
  has_phone: boolean
  website_status: WebsiteStatus
  verification_status: typeof verificationStatuses[number]
  crm_id: string | null
  score: number
  rank?: number
  score_band: 'VERY_PROMISING' | 'PROMISING' | 'MEDIUM' | 'LOW'
  confidence: keyof typeof confidenceLabels
  score_breakdown: Record<string, { points: number; maximum: number; reason: string }>
  qualification_type: string
  source_url: string
  source: string
  provider: string
  fetched_at: string
  calculated_at: string
}

export type Activity = { id: string; action: string; description: string; created_at: string }
export type CRMForm = {
  crm_status: typeof crmStatuses[number]
  priority: typeof priorities[number]
  notes: string
  favorite: boolean
  last_contacted_at: string | null
  rejection_reason: string | null
}
export type CRMLead = CRMForm & {
  business_id: string
  verification_status: Lead['verification_status']
  last_checked_at: string | null
  updated_at: string
  activity: Activity[]
}

export type RankResult = {
  items: Lead[]
  facets: { categories: string[]; districts: string[] }
  metrics: {
    total: number
    with_phone: number
    full_address: number
    very_promising: number
    average_score: number | null
    maximum_score: number | null
    with_exportable_phone: number
    phone_tag_without_value: number
  }
}

export function saveLead(id: string, value: Partial<CRMForm> = {}) {
  return api<CRMLead>(`/crm/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(value),
  })
}
