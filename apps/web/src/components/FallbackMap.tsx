import { useMemo, useState } from 'react'
import { websiteLabel, type Boundary, type Business, type BusinessMap } from '../lipetsk'

export default function FallbackMap({ boundary, points, selected }: {
  boundary: Boundary; points?: BusinessMap; selected?: Business
}) {
  const [detail, setDetail] = useState<{ name: string; website_status: Business['website_status'] }>()
  const [zoom, setZoom] = useState(1)
  const [center, setCenter] = useState<[number, number]>()
  const [west, south, east, north] = boundary.bbox
  const width = 720
  const height = 510
  const project = useMemo(() => ([lon, lat]: number[]): [number, number] => [
    20 + (lon - west) / (east - west) * (width - 40),
    20 + (north - lat) / (north - south) * (height - 40),
  ], [west, south, east, north])
  const path = useMemo(() => boundary.features.map((feature) => feature.geometry.coordinates.map(
    (polygon) => polygon.map((ring) => `M${ring.map((coord) => project(coord).join(',')).join('L')}Z`).join(''),
  ).join('')), [boundary, project])
  const point = detail ?? selected
  const [x, y] = center ?? (selected ? project([selected.lon, selected.lat]) : [width / 2, height / 2])
  const effectiveZoom = zoom === 1 && selected && !center ? 3 : zoom

  return <div className="city-map fallback-map" role="region" aria-label="Карта организаций Липецка">
    <svg aria-label="Схема районов и организаций" viewBox={`${x - width / (2 * effectiveZoom)} ${y - height / (2 * effectiveZoom)} ${width / effectiveZoom} ${height / effectiveZoom}`}>
      {path.map((value, index) => <path key={index} d={value} fill="rgba(17, 91, 157, 0.06)" fillRule="evenodd" stroke="#2c669c" strokeWidth={0.8} vectorEffect="non-scaling-stroke" />)}
      {points?.features.map((feature, index) => {
        const [cx, cy] = project(feature.geometry.coordinates)
        return <circle key={feature.id ?? index} cx={cx} cy={cy} r={5 / effectiveZoom}
          fill={feature.properties.website_status === 'NOT_TAGGED_IN_OSM' ? '#0b766b' : '#526581'}
          stroke="white" strokeWidth={0.8} vectorEffect="non-scaling-stroke"
          onClick={() => { setDetail(feature.properties); setCenter([cx, cy]) }}><title>{feature.properties.name}</title></circle>
      })}
    </svg>
    <div className="fallback-controls">
      <button type="button" aria-label="Приблизить карту" onClick={() => setZoom(Math.min(16, effectiveZoom * 2))}>+</button>
      <button type="button" aria-label="Отдалить карту" onClick={() => {
        if (effectiveZoom <= 2) setCenter([width / 2, height / 2])
        setZoom(Math.max(1, effectiveZoom / 2))
      }}>−</button>
    </div>
    {point && <p className="fallback-point"><strong>{point.name}</strong> · Сайт в OSM {websiteLabel(point.website_status).toLowerCase()}</p>}
    <a className="fallback-credit" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
  </div>
}
