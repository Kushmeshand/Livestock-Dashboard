import { useEffect, useRef } from "react";
import L from "leaflet";

export default function GpsMap({ locationData }) {
  const mapContainerRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const layerGroupRef = useRef(null);

  const hasFix = Boolean(locationData?.has_valid_fix && locationData?.latest);
  const lat = hasFix ? locationData.latest.lat : 28.6139;
  const lon = hasFix ? locationData.latest.lon : 77.2090;

  useEffect(() => {
    if (!mapContainerRef.current || mapInstanceRef.current) return;
    const map = L.map(mapContainerRef.current).setView([lat, lon], 16);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    layerGroupRef.current = L.layerGroup().addTo(map);
    mapInstanceRef.current = map;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapInstanceRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;
    group.clearLayers();

    if (!hasFix) return;

    const coords = (locationData.track || []).map((pt) => [pt.lat, pt.lon]);
    if (coords.length > 1) {
      L.polyline(coords, { color: "#10b981", weight: 3 }).addTo(group);
    }

    const marker = L.circleMarker([lat, lon], {
      radius: 9,
      fillColor: "#22c55e",
      color: "#ecfdf5",
      weight: 2,
      fillOpacity: 0.9,
    }).addTo(group);

    marker.bindPopup(
      `<strong>Animal ${locationData.animal_id}</strong><br/>Lat: ${lat.toFixed(5)}, Lon: ${lon.toFixed(5)}<br/>Fix: ${locationData.latest.timestamp}`
    );
    map.setView([lat, lon], 16);
  }, [locationData, hasFix, lat, lon]);

  return (
    <div className="space-y-3">
      {!hasFix && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-950/30 px-4 py-3 text-xs text-amber-200">
          No valid NEO-6M GPS fix received yet. Map shows farm reference viewport (28.6139, 77.2090) without fabricating animal coordinates.
        </div>
      )}
      <div ref={mapContainerRef} className="h-80 w-full rounded-xl border border-emerald-900/60 overflow-hidden z-0" />
      {hasFix && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="rounded-lg bg-[#0b1f16] border border-emerald-900/50 p-3">
            <div className="text-emerald-400 font-semibold">Latest Valid Coordinates</div>
            <div className="text-white font-mono mt-1">{lat.toFixed(6)}, {lon.toFixed(6)}</div>
          </div>
          <div className="rounded-lg bg-[#0b1f16] border border-emerald-900/50 p-3">
            <div className="text-emerald-400 font-semibold">Last Fix Timestamp</div>
            <div className="text-white font-mono mt-1">{locationData.latest.timestamp}</div>
          </div>
          <div className="rounded-lg bg-[#0b1f16] border border-emerald-900/50 p-3">
            <div className="text-emerald-400 font-semibold">Recorded Track Points</div>
            <div className="text-white font-mono mt-1">{locationData.track?.length || 0} points</div>
          </div>
        </div>
      )}
    </div>
  );
}