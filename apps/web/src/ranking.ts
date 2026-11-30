import { api, type WebsiteStatus } from './lipetsk'

export const crmStatuses = ['NEW', 'REVIEW', 'HIGH_PRIORITY', 'IN_PROGRESS', 'CONTACTED', 'NEGOTIATION', 'CLIENT', 'REJECTED', 'DO_NOT_CONTACT'] as const
export const priorities = ['LOW', 'NORMAL', 'HIGH', 'URGENT'] as const
export const verificationStatuses = ['UNCHECKED', 'SITE_FOUND', 'NOT_DISCOVERED', 'NEEDS_REVIEW', 'MANUAL_NO_SITE', 'CONFLICT'] as const

export const statusLabels = {
  NEW: 'Новый', REVIEW: 'На проверке', HIGH_PRIORITY: 'Высокий приоритет', IN_PROGRESS: 'В работе',
  CONTACTED: 'Связались', NEGOTIATION: 'Переговоры', CLIENT: 'Клиент',
  REJECTED: 'Отказ', DO_NOT_CONTACT: 'Не связываться',
  UNCHECKED: 'Сайт не проверен', SITE_FOUND: 'Сайт подтверждён', NOT_DISCOVERED: 'Сайт не найден',
  NEEDS_REVIEW: 'Требуется проверка', MANUAL_NO_SITE: 'Вручную отмечено отсутствие сайта', CONFLICT: 'Данные противоречат друг другу',
} as const

export const priorityLabels = { LOW: 'Низкий', NORMAL: 'Обычный', HIGH: 'Высокий', URGENT: 'Срочный' } as const
export const confidenceLabels = { LOW: 'Низкая', MEDIUM: 'Средняя', HIGH: 'Высокая' } as const

export type Lead = {
  business_id: string
  name: string
  category: string
  categories: string[]
  district: string | null
  address: string | null
  phone: string | null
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
  }
}

export function saveLead(id: string, value: Partial<CRMForm> = {}) {
  return api<CRMLead>(`/crm/${id}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(value),
  })
}
