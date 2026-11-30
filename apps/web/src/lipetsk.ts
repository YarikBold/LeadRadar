import type { FeatureCollection, MultiPolygon, Point } from 'geojson'

export const apiRoot = '/api/v1/lipetsk'
export const pageSize = 25
export const number = new Intl.NumberFormat('ru-RU')
export const date = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' })

export type WebsiteStatus = 'NOT_TAGGED_IN_OSM' | 'TAGGED_IN_OSM'

export type Filters = {
  category: string
  district: string
  website_status: WebsiteStatus | ''
  has_phone: boolean
  without_phone: boolean
  potential_lead: boolean
  has_address: boolean
  phone_and_full_address: boolean
  has_rating: boolean
}

export const emptyFilters: Filters = {
  category: '',
  district: '',
  website_status: '',
  has_phone: false,
  without_phone: false,
  potential_lead: false,
  has_address: false,
  phone_and_full_address: false,
  has_rating: false,
}

export type Business = {
  id: string
  osm_id: number
  osm_type: 'node' | 'way' | 'relation'
  name: string
  category: string
  district: string | null
  website_status: WebsiteStatus
  has_phone: boolean
  address: string | null
  rating: number | null
  lat: number
  lon: number
}

export type BusinessPage = { items: Business[]; total: number }
export type BusinessMap = FeatureCollection<Point, { name: string; website_status: WebsiteStatus }>
export type Boundary = Omit<FeatureCollection<MultiPolygon, { name: string }>, 'bbox'> & {
  center: [number, number]
  bbox: [number, number, number, number]
}

export type PhoneQuality = {
  with_phone_tag: number
  with_normalized_phone: number
  without_normalized_phone: number
  repeated_numbers: number
  organizations_with_repeated_phone: number
}

export type Summary = {
  total: number
  without_website: number
  with_website: number
  without_phone: number
  categories: { category: string; count: number }[]
  districts: { district: string | null; count: number }[]
  snapshot: {
    refreshed_at: string | null
    osm_timestamp: string | null
    next_attempt_at: string
    provider: 'vk_maps' | 'backup' | null
    last_error: string | null
    phone_quality: PhoneQuality | null
  } | null
}

const categoryLabels: Record<string, string> = {
  'shop=outpost': 'Пункты выдачи заказов',
  'shop=supermarket': 'Супермаркеты',
  'amenity=pharmacy': 'Аптеки',
  'healthcare=pharmacy': 'Аптеки · здравоохранение',
  'shop=clothes': 'Одежда',
  'amenity=cafe': 'Кафе',
  'shop=convenience': 'Продуктовые магазины',
  'amenity=kindergarten': 'Детские сады',
  'amenity=bank': 'Банки',
  'amenity=fast_food': 'Быстрое питание',
  'shop=alcohol': 'Алкогольные магазины',
  'amenity=school': 'Школы',
  'office=government': 'Государственные учреждения',
  'amenity=fuel': 'Автозаправки',
  'shop=mobile_phone': 'Магазины мобильной связи',
  'shop=beauty': 'Салоны красоты',
  'shop=hairdresser': 'Парикмахерские',
  'amenity=restaurant': 'Рестораны',
  'amenity=doctors': 'Врачебные кабинеты',
  'amenity=post_office': 'Почтовые отделения',
  'shop=books': 'Книжные магазины',
  'shop=car_repair': 'Автосервисы',
  'healthcare=clinic': 'Клиники · здравоохранение',
  'amenity=clinic': 'Клиники',
}

export function categoryLabel(category: string) {
  return categoryLabels[category] ?? category.replaceAll('_', ' ')
}

export function websiteLabel(status: WebsiteStatus) {
  return status === 'NOT_TAGGED_IN_OSM' ? 'Не указан' : 'Указан'
}

export class ApiError extends Error {
  readonly status: number
  readonly retryAfter: number

  constructor(status: number, retryAfter: number) {
    super('Ошибка запроса')
    this.status = status
    this.retryAfter = retryAfter
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(apiRoot + path, { cache: 'no-store', ...init })
  if (!response.ok) {
    throw new ApiError(response.status, Number(response.headers.get('Retry-After')) || 0)
  }
  return response.json() as Promise<T>
}
