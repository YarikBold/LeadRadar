import { useEffect, useRef, useState } from 'react'
import { Map, NavigationControl, Popup, setWorkerUrl, type GeoJSONSource } from 'maplibre-gl'
import type { Boundary, Business, BusinessMap, WebsiteStatus } from '../lipetsk'
import { websiteLabel } from '../lipetsk'
import FallbackMap from './FallbackMap'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'

setWorkerUrl(workerUrl)

const empty: BusinessMap = { type: 'FeatureCollection', features: [] }

function showPoint(map: Map, coordinates: [number, number], name: string, status: WebsiteStatus) {
  const content = document.createElement('div')
  const title = document.createElement('strong')
  title.textContent = name
  const note = document.createElement('div')
  note.textContent = `Сайт в OSM: ${websiteLabel(status).toLowerCase()}`
  content.append(title, note)
  return new Popup({ offset: 10 }).setLngLat(coordinates).setDOMContent(content).addTo(map)
}

export default function CityMap({
  boundary, points, selected,
}: {
  boundary: Boundary
  points?: BusinessMap
  selected?: Business
}) {
  const host = useRef<HTMLDivElement>(null)
  const map = useRef<Map | null>(null)
  const popup = useRef<Popup | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!host.current) return
    setLoaded(false)
    const [west, south, east, north] = boundary.bbox
    let instance: Map
    try {
      instance = new Map({
        container: host.current,
        center: boundary.center,
        bounds: [west, south, east, north],
        fitBoundsOptions: { padding: 22, duration: 0 },
        maxBounds: [west - 0.3, south - 0.2, east + 0.3, north + 0.2],
        maxZoom: 18,
        style: {
          version: 8,
          sources: {
            streets: {
              type: 'raster',
              tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
              tileSize: 256,
              maxzoom: 19,
              attribution: '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>',
            },
            boundary: { type: 'geojson', data: boundary },
            businesses: { type: 'geojson', data: empty, cluster: true, clusterRadius: 38, clusterMaxZoom: 14 },
          },
          layers: [
            { id: 'background', type: 'background', paint: { 'background-color': '#e1e9eb' } },
            { id: 'streets', type: 'raster', source: 'streets', paint: { 'raster-saturation': -0.52 } },
            {
              id: 'districts', type: 'fill', source: 'boundary',
              paint: { 'fill-color': '#2160bc', 'fill-opacity': 0.045 },
            },
            {
              id: 'boundary-line', type: 'line', source: 'boundary',
              paint: { 'line-color': '#1859ac', 'line-width': 1.5, 'line-opacity': 0.72 },
            },
            {
              id: 'clusters', type: 'circle', source: 'businesses', filter: ['has', 'point_count'],
              paint: {
                'circle-color': '#205bc9',
                'circle-radius': ['step', ['get', 'point_count'], 9, 25, 13, 100, 18, 400, 24],
                'circle-stroke-color': '#fff',
                'circle-stroke-width': 2,
                'circle-opacity': 0.9,
              },
            },
            {
              id: 'points', type: 'circle', source: 'businesses', filter: ['!', ['has', 'point_count']],
              paint: {
                'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, 3, 16, 6],
                'circle-color': ['match', ['get', 'website_status'], 'NOT_TAGGED_IN_OSM', '#0b766b', '#526581'],
                'circle-stroke-color': '#fff',
                'circle-stroke-width': 0.8,
              },
            },
          ],
        },
      })
    } catch {
      setFailed(true)
      return
    }

    instance.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    map.current = instance
    instance.once('load', () => setLoaded(true))
    instance.on('click', 'clusters', async (event) => {
      const feature = event.features?.[0]
      if (feature?.geometry.type !== 'Point') return
      const source = instance.getSource<GeoJSONSource>('businesses')
      if (!source) return
      const zoom = await source.getClusterExpansionZoom(Number(feature.properties.cluster_id)).catch(() => null)
      if (zoom !== null && map.current === instance) {
        instance.easeTo({ center: [feature.geometry.coordinates[0], feature.geometry.coordinates[1]], zoom })
      }
    })
    instance.on('click', 'points', (event) => {
      const feature = event.features?.[0]
      if (feature?.geometry.type !== 'Point') return
      popup.current?.remove()
      popup.current = showPoint(
        instance, [feature.geometry.coordinates[0], feature.geometry.coordinates[1]],
        String(feature.properties.name), feature.properties.website_status as WebsiteStatus,
      )
    })
    for (const layer of ['points', 'clusters']) {
      instance.on('mouseenter', layer, () => { instance.getCanvas().style.cursor = 'pointer' })
      instance.on('mouseleave', layer, () => { instance.getCanvas().style.cursor = '' })
    }
    return () => {
      popup.current?.remove()
      instance.remove()
      map.current = null
    }
  }, [boundary])

  useEffect(() => {
    if (!loaded) return
    popup.current?.remove()
    map.current?.getSource<GeoJSONSource>('businesses')?.setData(points ?? empty)
  }, [loaded, points])

  useEffect(() => {
    const instance = map.current
    if (!loaded || !instance || !selected) return
    const coordinates: [number, number] = [selected.lon, selected.lat]
    instance.flyTo({ center: coordinates, zoom: 16 })
    popup.current?.remove()
    popup.current = showPoint(instance, coordinates, selected.name, selected.website_status)
  }, [loaded, selected])

  if (failed) return <FallbackMap boundary={boundary} points={points} selected={selected} />
  return <div className="city-map" role="region" aria-label="Карта организаций Липецка" ref={host} />
}
