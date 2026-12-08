from __future__ import annotations

import copy
import json
import math
import urllib.request
from typing import Any

import streamlit as st

st.set_page_config(
    page_title="Mangrove Mountain Caddy · KISS",
    page_icon="⛳",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2rem;
            max-width: 680px;
        }
        .cue-banner {
            background: #111827;
            color: #F9FAFB;
            border-left: 8px solid #10B981;
            border-radius: 12px;
            padding: 1.15rem 1.25rem;
            margin: 0.75rem 0 1.1rem 0;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.14);
        }
        .cue-label {
            font-size: 0.78rem;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: #6EE7B7;
            font-weight: 700;
            margin-bottom: 0.25rem;
        }
        .cue-text {
            font-size: 1.55rem;
            font-weight: 800;
            line-height: 1.25;
            letter-spacing: 0.01em;
        }
        .aim-box {
            background: #F3F4F6;
            color: #111827;
            border-radius: 10px;
            padding: 0.9rem 1.1rem;
            margin-top: 0.6rem;
            font-size: 1.05rem;
            font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Mangrove Mountain 9-Hole Baseline & Pure-Python GPS Helpers
# ---------------------------------------------------------------------------
COURSE_LAT = -33.2911
COURSE_LON = 151.2378
EARTH_RADIUS_M = 6_371_000.0
DEFAULT_GREEN_HALF_DEPTH_M = 12.0

MANGROVE_HOLES = [
    {"hole": 1,  "green": 1, "men_par": 4, "men_dist": 340, "men_si": 5,  "men_tee": "White", "ladies_par": 4, "ladies_dist": 340, "ladies_si": 6,  "ladies_tee": "Red"},
    {"hole": 2,  "green": 2, "men_par": 4, "men_dist": 386, "men_si": 1,  "men_tee": "White", "ladies_par": 5, "ladies_dist": 370, "ladies_si": 9,  "ladies_tee": "Red"},
    {"hole": 3,  "green": 3, "men_par": 4, "men_dist": 301, "men_si": 9,  "men_tee": "White", "ladies_par": 4, "ladies_dist": 286, "ladies_si": 14, "ladies_tee": "Red"},
    {"hole": 4,  "green": 4, "men_par": 5, "men_dist": 427, "men_si": 7,  "men_tee": "White", "ladies_par": 5, "ladies_dist": 427, "ladies_si": 8,  "ladies_tee": "Red"},
    {"hole": 5,  "green": 5, "men_par": 3, "men_dist": 121, "men_si": 15, "men_tee": "White", "ladies_par": 3, "ladies_dist": 121, "ladies_si": 16, "ladies_tee": "Red"},
    {"hole": 6,  "green": 6, "men_par": 3, "men_dist": 125, "men_si": 14, "men_tee": "White", "ladies_par": 3, "ladies_dist": 120, "ladies_si": 11, "ladies_tee": "Red"},
    {"hole": 7,  "green": 7, "men_par": 5, "men_dist": 442, "men_si": 3,  "men_tee": "White", "ladies_par": 5, "ladies_dist": 330, "ladies_si": 3,  "ladies_tee": "Red"},
    {"hole": 8,  "green": 8, "men_par": 3, "men_dist": 157, "men_si": 11, "men_tee": "White", "ladies_par": 3, "ladies_dist": 157, "ladies_si": 5,  "ladies_tee": "Red"},
    {"hole": 9,  "green": 9, "men_par": 4, "men_dist": 238, "men_si": 18, "men_tee": "White", "ladies_par": 4, "ladies_dist": 238, "ladies_si": 18, "ladies_tee": "Red"},
    {"hole": 10, "green": 1, "men_par": 4, "men_dist": 335, "men_si": 8,  "men_tee": "Green", "ladies_par": 4, "ladies_dist": 325, "ladies_si": 7,  "ladies_tee": "Yellow"},
    {"hole": 11, "green": 2, "men_par": 4, "men_dist": 356, "men_si": 2,  "men_tee": "Green", "ladies_par": 4, "ladies_dist": 340, "ladies_si": 1,  "ladies_tee": "Yellow"},
    {"hole": 12, "green": 3, "men_par": 4, "men_dist": 271, "men_si": 13, "men_tee": "Green", "ladies_par": 4, "ladies_dist": 259, "ladies_si": 10, "ladies_tee": "Yellow"},
    {"hole": 13, "green": 4, "men_par": 5, "men_dist": 422, "men_si": 6,  "men_tee": "Green", "ladies_par": 5, "ladies_dist": 372, "ladies_si": 13, "ladies_tee": "Yellow"},
    {"hole": 14, "green": 5, "men_par": 3, "men_dist": 111, "men_si": 16, "men_tee": "Green", "ladies_par": 3, "ladies_dist": 111, "ladies_si": 17, "ladies_tee": "Yellow"},
    {"hole": 15, "green": 6, "men_par": 3, "men_dist": 145, "men_si": 12, "men_tee": "Green", "ladies_par": 3, "ladies_dist": 137, "ladies_si": 12, "ladies_tee": "Yellow"},
    {"hole": 16, "green": 7, "men_par": 5, "men_dist": 412, "men_si": 4,  "men_tee": "Green", "ladies_par": 5, "ladies_dist": 427, "ladies_si": 2,  "ladies_tee": "Yellow"},
    {"hole": 17, "green": 8, "men_par": 3, "men_dist": 157, "men_si": 10, "men_tee": "Green", "ladies_par": 3, "ladies_dist": 157, "ladies_si": 4,  "ladies_tee": "Yellow"},
    {"hole": 18, "green": 9, "men_par": 4, "men_dist": 226, "men_si": 17, "men_tee": "Green", "ladies_par": 4, "ladies_dist": 226, "ladies_si": 15, "ladies_tee": "Yellow"},
]

DEFAULT_BAG = [
    ("Driver", 215),
    ("3 Wood", 195),
    ("Hybrid", 175),
    ("5 Iron", 160),
    ("6 Iron", 150),
    ("7 Iron", 140),
    ("8 Iron", 130),
    ("9 Iron", 120),
    ("PW", 108),
    ("GW", 95),
    ("SW", 80),
]

GPS_FIELDS = (
    "tee_lat",
    "tee_lon",
    "tee_elev_m",
    "front_lat",
    "front_lon",
    "green_lat",
    "green_lon",
    "green_elev_m",
    "back_lat",
    "back_lon",
    "bearing_deg",
)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = min(1.0, max(0.0, math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2))
    return 2.0 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    y = math.sin(dlam) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    return 0.0 if abs(x) < 1e-12 and abs(y) < 1e-12 else (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def compass_dir(deg: float) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[int((deg + 22.5) // 45) % 8]


def fetch_elevation_m(lat: float, lon: float, timeout: float = 4.0) -> float | None:
    try:
        url = f"https://api.open-meteo.com/v1/elevation?latitude={lat:.6f}&longitude={lon:.6f}"
        req = urllib.request.Request(url, headers={"User-Agent": "mangrove-caddy/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        elevs = data.get("elevation")
        if isinstance(elevs, list) and elevs and elevs[0] is not None:
            return round(float(elevs[0]), 1)
    except Exception:
        return None
    return None


def export_shared_course_json(mapped: dict[int, dict[str, Any]], tee_group: str) -> str:
    """Export 18-hole JSON compatible with Rusty's Social Golf & Caddy (`courses/mangrove_mountain.json`)."""
    is_ladies = "ladies" in tee_group.lower() or "red" in tee_group.lower()
    holes_out = []
    for h in MANGROVE_HOLES:
        entry: dict[str, Any] = {
            "number": h["hole"],
            "par": h["ladies_par"] if is_ladies else h["men_par"],
            "stroke_index": h["ladies_si"] if is_ladies else h["men_si"],
            "distance_m": h["ladies_dist"] if is_ladies else h["men_dist"],
        }
        gps = mapped.get(h["green"], {})
        for fld in GPS_FIELDS:
            if gps.get(fld) is not None:
                entry[fld] = gps[fld]
        holes_out.append(entry)

    if is_ladies:
        course_name = "Mangrove Mountain Memorial Club — Ladies (Par 71)"
        tee_label = "Red / Yellow (Scratch 72 · Slope 117)"
        notes = "Ladies: Front 9 Red (2,389m) / Back 9 Yellow (2,354m), Par 71 (4,743m), Scratch 72 / Slope 117. Flag positions: Front=RED, Middle=WHITE, Back=YELLOW."
    else:
        course_name = "Mangrove Mountain Memorial Club (Par 70)"
        tee_label = "White / Green (Scratch 66 · Slope 111)"
        notes = "Men: Front 9 White (2,537m) / Back 9 Green (2,435m), Par 70 (4,972m), Scratch 66 / Slope 111. Flag positions: Front=RED, Middle=WHITE, Back=YELLOW."

    payload = {
        "name": course_name,
        "tee": tee_label,
        "pro_shop": {
            "name": "Mangrove Mountain Memorial Club Pro Shop",
            "phone": "02 4373 1126",
            "notes": notes,
        },
        "location": {
            "name": "Mangrove Mountain, NSW",
            "latitude": COURSE_LAT,
            "longitude": COURSE_LON,
            "bom_state": "nsw",
            "bom_district": "Hunter",
        },
        "holes": holes_out,
    }
    return json.dumps(payload, indent=2) + "\n"


def import_shared_course_json(raw_bytes: bytes) -> dict[int, dict[str, Any]]:
    data = json.loads(raw_bytes.decode("utf-8"))
    imported: dict[int, dict[str, Any]] = {}
    for h in data.get("holes", []):
        num = int(h["number"])
        base = num if num <= 9 else num - 9
        if not 1 <= base <= 9:
            continue
        cur = imported.setdefault(base, {})
        for fld in GPS_FIELDS:
            if h.get(fld) is not None and fld not in cur:
                cur[fld] = float(h[fld])
    return imported


# ---------------------------------------------------------------------------
# CCv2 Components: Live Phone GPS & Satellite Click-Mapper
# ---------------------------------------------------------------------------
_GPS_HTML = """
<div class="rm-gps">
  <div class="rm-row">
    <button id="btn-once" type="button" class="rm-btn rm-pri">📍 Get Live GPS</button>
    <button id="btn-watch" type="button" class="rm-btn rm-sec">📡 Live Track: OFF</button>
  </div>
  <div id="map-row" class="rm-row" style="display:none;margin-top:6px;">
    <button type="button" class="rm-btn rm-tee" data-pin="tee">🔵 Save Tee</button>
    <button type="button" class="rm-btn rm-fr" data-pin="front">🟠 Save Front</button>
    <button type="button" class="rm-btn rm-mid" data-pin="middle">🟢 Save Middle</button>
    <button type="button" class="rm-btn rm-bk" data-pin="back">🔴 Save Back</button>
  </div>
  <div id="gps-stat" class="rm-stat">Tap Get Live GPS outdoors for ±2–5 m distance.</div>
</div>
"""

_GPS_CSS = """
.rm-gps { font-family: system-ui, -apple-system, sans-serif; }
.rm-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 6px; }
.rm-btn { min-height: 42px; padding: 6px 10px; border-radius: 8px; border: 1px solid #334155; font-weight: 700; font-size: 0.9rem; cursor: pointer; }
.rm-pri { background: #10B981; color: #052E16; border-color: #059669; }
.rm-sec { background: #1E293B; color: #F8FAFC; }
.rm-on  { background: #0284C7; color: #FFFFFF; }
.rm-tee { background: #1E3A8A; color: #DBEAFE; }
.rm-fr  { background: #78350F; color: #FEF3C7; }
.rm-mid { background: #14532D; color: #DCFCE7; }
.rm-bk  { background: #7F1D1D; color: #FEE2E2; }
.rm-stat { margin-top: 6px; font-size: 0.82rem; color: #CBD5E1; background: #0F172A; border: 1px solid #1E293B; border-radius: 6px; padding: 5px 8px; }
"""

_GPS_JS = """
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const btnOnce = parentElement.querySelector("#btn-once");
  const btnWatch = parentElement.querySelector("#btn-watch");
  const mapRow = parentElement.querySelector("#map-row");
  const stat = parentElement.querySelector("#gps-stat");
  if (!btnOnce || !btnWatch || !mapRow || !stat) return;

  mapRow.style.display = (data && data.show_mapper) ? "grid" : "none";
  const holeLbl = (data && data.hole_label) || "";
  let watchId = null;

  function emit(key, pos, extra = {}) {
    const c = pos.coords;
    const acc = typeof c.accuracy === "number" ? Number(c.accuracy.toFixed(1)) : 99;
    const p = {
      lat: Number(c.latitude.toFixed(6)),
      lon: Number(c.longitude.toFixed(6)),
      accuracy_m: acc,
      altitude_m: typeof c.altitude === "number" ? Number(c.altitude.toFixed(1)) : null,
      ts: Date.now(),
      ...extra,
    };
    stat.textContent = `${extra.pin_type ? "Saved " + extra.pin_type.toUpperCase() + " " + holeLbl : "GPS Fix"}: ${p.lat.toFixed(5)}, ${p.lon.toFixed(5)} (±${acc}m)`;
    setTriggerValue(key, p);
  }

  function grab(cb) {
    if (!navigator.geolocation) { stat.textContent = "Geolocation unsupported."; return; }
    stat.textContent = "Acquiring GPS...";
    navigator.geolocation.getCurrentPosition(cb, (e) => { stat.textContent = "GPS error: " + (e.message || e.code); }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 });
  }

  btnOnce.onclick = () => grab((p) => emit("fix", p));
  btnWatch.onclick = () => {
    if (!navigator.geolocation) { stat.textContent = "Geolocation unsupported."; return; }
    if (watchId !== null) {
      navigator.geolocation.clearWatch(watchId); watchId = null;
      btnWatch.textContent = "📡 Live Track: OFF"; btnWatch.className = "rm-btn rm-sec";
      stat.textContent = "Live GPS paused."; return;
    }
    btnWatch.textContent = "📡 Live Track: ON"; btnWatch.className = "rm-btn rm-on";
    watchId = navigator.geolocation.watchPosition(
      (p) => { if ((p.coords.accuracy || 99) <= 30) emit("fix", p); },
      (e) => { stat.textContent = "Track error: " + (e.message || e.code); },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 2000 }
    );
  };
  mapRow.querySelectorAll("button[data-pin]").forEach((b) => {
    b.onclick = () => grab((p) => emit("pin", p, { pin_type: b.getAttribute("data-pin") }));
  });
  return () => { if (watchId !== null && navigator.geolocation) navigator.geolocation.clearWatch(watchId); };
}
"""

_GPS_COMP = st.components.v2.component("rusty_master_gps_locator", html=_GPS_HTML, css=_GPS_CSS, js=_GPS_JS)


_SAT_HTML = """
<div>
  <div id="sat-msg" style="font-size:0.83rem;font-weight:700;color:#BAE6FD;background:#0F172A;border:1px solid #0284C7;border-radius:6px;padding:5px 8px;margin-bottom:6px;">Loading satellite map...</div>
  <div id="sat-div" style="width:100%;height:370px;border-radius:10px;border:1px solid #334155;"></div>
</div>
"""

_SAT_JS = """
function loadLeaflet() {
  if (window.L) return Promise.resolve(window.L);
  if (window._rmLeaflet) return window._rmLeaflet;
  window._rmLeaflet = new Promise((resolve, reject) => {
    if (!document.getElementById("rm-lf-css")) {
      const l = document.createElement("link");
      l.id = "rm-lf-css"; l.rel = "stylesheet"; l.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
      document.head.appendChild(l);
    }
    const s = document.createElement("script");
    s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    s.onload = () => resolve(window.L);
    s.onerror = reject;
    document.head.appendChild(s);
  });
  return window._rmLeaflet;
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const el = parentElement.querySelector("#sat-div");
  const msg = parentElement.querySelector("#sat-msg");
  if (!el || !msg) return;

  const lat = (data && typeof data.lat === "number") ? data.lat : -33.2911;
  const lon = (data && typeof data.lon === "number") ? data.lon : 151.2378;
  const pin = (data && data.active_pin) || "middle";
  const markers = (data && Array.isArray(data.markers)) ? data.markers : [];
  msg.textContent = `Active pin: ${pin.toUpperCase()} — Click directly on the green/tee in the satellite view.`;
  el._rmPin = pin;
  el._rmEmit = setTriggerValue;

  loadLeaflet().then((L) => {
    if (!el._rmMap) {
      const m = L.map(el).setView([lat, lon], 17);
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19 }).addTo(m);
      el._rmLayer = L.layerGroup().addTo(m);
      m.on("click", (ev) => {
        if (el._rmEmit) {
          el._rmEmit("clicked", { pin_type: el._rmPin || "middle", lat: Number(ev.latlng.lat.toFixed(6)), lon: Number(ev.latlng.lng.toFixed(6)), ts: Date.now() });
        }
      });
      el._rmMap = m;
      el._rmCenter = `${lat.toFixed(5)},${lon.toFixed(5)}`;
      setTimeout(() => m.invalidateSize(), 120);
    } else {
      const nc = `${lat.toFixed(5)},${lon.toFixed(5)}`;
      if (el._rmCenter !== nc) { el._rmMap.setView([lat, lon], 17); el._rmCenter = nc; }
    }
    el._rmLayer.clearLayers();
    markers.forEach((mk) => {
      L.circleMarker([mk.lat, mk.lon], { radius: 7, color: "#fff", weight: 2, fillColor: mk.color, fillOpacity: 0.9 })
        .bindTooltip(mk.label, { permanent: true, direction: "top" })
        .addTo(el._rmLayer);
    });
  }).catch(() => { msg.textContent = "Satellite tiles unavailable offline. Use Walk-and-Tap GPS."; });
}
"""

_SAT_COMP = st.components.v2.component("rusty_master_sat_mapper", html=_SAT_HTML, js=_SAT_JS, isolate_styles=False)


# ---------------------------------------------------------------------------
# App State & Pin Recording
# ---------------------------------------------------------------------------
DEFAULT_MAPPED_GREENS: dict[int, dict[str, Any]] = {
    1: {
        "tee_lat": -33.2914, "tee_lon": 151.2379, "tee_elev_m": 349.0,
        "front_lat": -33.2936, "front_lon": 151.24006,
        "green_lat": -33.29368, "green_lon": 151.24014, "green_elev_m": 320.0,
        "back_lat": -33.29376, "back_lon": 151.24022,
        "bearing_deg": 140.6,
    },
    2: {
        "tee_lat": -33.2947, "tee_lon": 151.2406, "tee_elev_m": 328.0,
        "front_lat": -33.29135, "front_lon": 151.24095,
        "green_lat": -33.29125, "green_lon": 151.24096, "green_elev_m": 317.0,
        "back_lat": -33.29115, "back_lon": 151.24097,
        "bearing_deg": 5.0,
    },
    9: {
        "tee_lat": -33.28908, "tee_lon": 151.23845, "tee_elev_m": 336.0,
        "front_lat": -33.29112, "front_lon": 151.2385,
        "green_lat": -33.29122, "green_lon": 151.2385, "green_elev_m": 336.0,
        "back_lat": -33.29132, "back_lon": 151.2385,
        "bearing_deg": 178.9,
    },
}

ss = st.session_state
ss.setdefault("mapped_holes", copy.deepcopy(DEFAULT_MAPPED_GREENS))


def record_hole_pin(hole_num: int, pin_type: str, lat: float, lon: float, alt: float | None = None) -> str:
    entry = ss.mapped_holes.setdefault(hole_num, {})
    elev = fetch_elevation_m(lat, lon)
    if elev is None and alt is not None:
        elev = round(float(alt), 1)
    if pin_type == "tee":
        entry["tee_lat"], entry["tee_lon"] = round(lat, 6), round(lon, 6)
        if elev is not None:
            entry["tee_elev_m"] = elev
    elif pin_type == "front":
        entry["front_lat"], entry["front_lon"] = round(lat, 6), round(lon, 6)
    elif pin_type == "middle":
        entry["green_lat"], entry["green_lon"] = round(lat, 6), round(lon, 6)
        if elev is not None:
            entry["green_elev_m"] = elev
    elif pin_type == "back":
        entry["back_lat"], entry["back_lon"] = round(lat, 6), round(lon, 6)

    if entry.get("tee_lat") is not None and entry.get("green_lat") is not None:
        entry["bearing_deg"] = round(
            bearing_deg(entry["tee_lat"], entry["tee_lon"], entry["green_lat"], entry["green_lon"]), 1
        )
    return f"Saved Green #{hole_num} {pin_type.upper()}: {lat:.5f}, {lon:.5f}" + (f" ({elev:.0f}m elev)" if elev else "")


# ---------------------------------------------------------------------------
# Main KISS UI
# ---------------------------------------------------------------------------
st.title("⛳ Mangrove Mountain Caddy")

c_tee, c_hole = st.columns([1.2, 2])
with c_tee:
    tee = st.radio("Tees", ["Men (White/Green)", "Ladies (Red/Yellow)"], horizontal=True)
    is_ladies = tee.startswith("Ladies")
with c_hole:
    hole_num = st.selectbox(
        "Hole (1–18)",
        options=[h["hole"] for h in MANGROVE_HOLES],
        format_func=lambda n: (
            f"Hole {n} · Par {MANGROVE_HOLES[n-1]['ladies_par' if is_ladies else 'men_par']} · "
            f"{MANGROVE_HOLES[n-1]['ladies_dist' if is_ladies else 'men_dist']}m · "
            f"{MANGROVE_HOLES[n-1]['ladies_tee' if is_ladies else 'men_tee']} "
            f"(SI {MANGROVE_HOLES[n-1]['ladies_si' if is_ladies else 'men_si']})"
        ),
    )

hole = MANGROVE_HOLES[hole_num - 1]
base_green = hole["green"]
hole_par = hole["ladies_par"] if is_ladies else hole["men_par"]
stock_m = hole["ladies_dist"] if is_ladies else hole["men_dist"]
hole_si = hole["ladies_si"] if is_ladies else hole["men_si"]
tee_color = hole["ladies_tee"] if is_ladies else hole["men_tee"]
hgps = ss.mapped_holes.get(base_green, {})

st.markdown(
    """
    <div class="cue-banner">
        <div class="cue-label">Pre-Shot Routine · Stay In The Barrel</div>
        <div class="cue-text">HIPS, HIPS — STAY WITH THE BALL</div>
    </div>
    """,
    unsafe_allow_html=True,
)

m1, m2, m3 = st.columns(3)
m1.metric("Hole", f"#{hole['hole']} · Grn {base_green}")
m2.metric("Par / SI", f"Par {hole_par} · SI {hole_si}")
m3.metric(f"{tee_color} Tee", f"{stock_m} m")

st.divider()

st.subheader("🔭 Rangefinder")
st.caption("🚩 Mangrove Flags: **Front = RED · Middle = WHITE · Back = YELLOW**")
gps_res = _GPS_COMP(
    data={"show_mapper": False, "hole_label": f"H{hole_num} (Grn {base_green})"},
    key=f"rm_gps_{hole_num}",
    on_fix_change=lambda: None,
    on_pin_change=lambda: None,
)
fix_raw = getattr(gps_res, "fix", None)
if isinstance(fix_raw, dict) and fix_raw.get("ts") and fix_raw["ts"] != ss.get("_rm_fix_ts"):
    ss._rm_fix_ts = fix_raw["ts"]
    p_elev = fix_raw.get("altitude_m")
    if p_elev is None:
        p_elev = fetch_elevation_m(float(fix_raw["lat"]), float(fix_raw["lon"]))
    ss.rm_live_fix = {**fix_raw, "elevation_m": p_elev}

live_fix = ss.get("rm_live_fix")
laser_key = f"laser_{hole_num}_{tee}"
if laser_key not in ss:
    ss[laser_key] = int(stock_m)
if "slope_m" not in ss:
    ss.slope_m = 0

if live_fix and hgps.get("green_lat") is not None:
    mid_d = haversine_m(live_fix["lat"], live_fix["lon"], hgps["green_lat"], hgps["green_lon"])
    fr_d = (
        haversine_m(live_fix["lat"], live_fix["lon"], hgps["front_lat"], hgps["front_lon"])
        if hgps.get("front_lat") is not None
        else max(0.0, mid_d - DEFAULT_GREEN_HALF_DEPTH_M)
    )
    bk_d = (
        haversine_m(live_fix["lat"], live_fix["lon"], hgps["back_lat"], hgps["back_lon"])
        if hgps.get("back_lat") is not None
        else mid_d + DEFAULT_GREEN_HALF_DEPTH_M
    )
    brg = bearing_deg(live_fix["lat"], live_fix["lon"], hgps["green_lat"], hgps["green_lon"])
    elev_d = 0
    if live_fix.get("elevation_m") is not None and hgps.get("green_elev_m") is not None:
        elev_d = int(round(hgps["green_elev_m"] - live_fix["elevation_m"]))

    g1, g2, g3, g4 = st.columns(4)
    g1.metric("Front", f"{round(fr_d)} m")
    g2.metric("Middle", f"{round(mid_d)} m")
    g3.metric("Back", f"{round(bk_d)} m")
    g4.metric("Bearing / Slope", compass_dir(brg), f"{elev_d:+d} m elev")
    if st.button("📌 Use GPS Distance & Slope", key="btn_use_gps_kiss", width="stretch"):
        ss[laser_key] = max(10, min(600, int(round(mid_d))))
        ss.slope_m = max(-40, min(40, elev_d))
        st.rerun()
elif hgps.get("green_lat") is None:
    st.caption(
        f"Green #{base_green} (Holes {base_green} & {base_green + 9}) isn't GPS-mapped yet — "
        "open **🗺️ Map Mangrove Mountain Greens** below to tap it in."
    )

r1, r2, r3 = st.columns(3)
with r1:
    laser_m = st.number_input("Laser (m)", min_value=10, max_value=600, step=1, key=laser_key)
with r2:
    slope_m = st.number_input(
        "Slope (+/- m)",
        min_value=-40,
        max_value=40,
        step=1,
        key="slope_m",
        help="+ uphill (plays longer), - downhill (plays shorter)",
    )
with r3:
    wind = st.selectbox(
        "Wind",
        ["Calm (0)", "Light Head (+5m)", "Strong Head (+12m)", "Light Tail (-5m)", "Strong Tail (-10m)"],
    )

wind_adj = {
    "Calm (0)": 0,
    "Light Head (+5m)": 5,
    "Strong Head (+12m)": 12,
    "Light Tail (-5m)": -5,
    "Strong Tail (-10m)": -10,
}[wind]

plays_like = max(10, int(round(laser_m + slope_m + wind_adj)))

with st.expander("🎒 My Club Distances (edit anytime)", expanded=False):
    bag = []
    cols = st.columns(3)
    for idx, (club_name, default_dist) in enumerate(DEFAULT_BAG):
        with cols[idx % 3]:
            d = st.number_input(
                f"{club_name} (m)",
                min_value=30,
                max_value=320,
                value=default_dist,
                step=1,
                key=f"bag_{club_name}",
            )
            bag.append((club_name, d))

best_club, best_dist = min(bag, key=lambda item: abs(item[1] - plays_like))

res1, res2 = st.columns(2)
res1.metric("Plays-Like Distance", f"{plays_like} m", f"{plays_like - laser_m:+d} m adj")
res2.metric("Suggested Club", best_club, f"Stock {best_dist} m")

st.markdown(
    """
    <div class="aim-box">
        🎯 <strong>Target Line:</strong> Aim <strong>left-centre</strong> to allow for your small miss right.
        Lift arms &amp; cock wrists as one — watch the ball leave before looking up.
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Collapsible Course Mapper (Walk-and-Tap + Satellite + Shared JSON Sync)
# ---------------------------------------------------------------------------
mapped_count = sum(1 for g in range(1, 10) if ss.mapped_holes.get(g, {}).get("green_lat") is not None)
with st.expander(f"🗺️ Map Mangrove Mountain Greens ({mapped_count}/9 greens mapped)", expanded=False):
    t_walk, t_sat, t_json = st.tabs(["🚶 Walk-and-Tap", "🛰️ Satellite Click", "📂 Share JSON"])

    with t_walk:
        st.caption(f"Standing on Green #{base_green} (Holes {base_green} & {base_green + 9})? Tap the matching button to save GPS + elevation.")
        walk_res = _GPS_COMP(
            data={"show_mapper": True, "hole_label": f"Grn {base_green}"},
            key=f"rm_walk_{base_green}",
            on_fix_change=lambda: None,
            on_pin_change=lambda: None,
        )
        pin_raw = getattr(walk_res, "pin", None)
        if isinstance(pin_raw, dict) and pin_raw.get("ts") and pin_raw["ts"] != ss.get("_rm_pin_ts"):
            ss._rm_pin_ts = pin_raw["ts"]
            msg = record_hole_pin(base_green, pin_raw["pin_type"], pin_raw["lat"], pin_raw["lon"], pin_raw.get("altitude_m"))
            st.success(msg)
            st.rerun()

    with t_sat:
        sat_pin = st.pills(
            "Pin to place",
            ["tee", "front", "middle", "back"],
            default="middle",
            format_func=lambda p: {"tee": "🔵 Tee", "front": "🟠 Front", "middle": "🟢 Middle", "back": "🔴 Back"}[p],
            selection_mode="single",
            key="rm_sat_pin",
        ) or "middle"
        markers = []
        for kind, lbl, col in (("tee", "Tee", "#3B82F6"), ("front", "Front", "#F59E0B"), ("green", "Mid", "#10B981"), ("back", "Back", "#EF4444")):
            if hgps.get(f"{kind}_lat") is not None:
                markers.append({"label": f"G{base_green} {lbl}", "color": col, "lat": hgps[f"{kind}_lat"], "lon": hgps[f"{kind}_lon"]})
        c_lat = float(hgps.get("green_lat") or hgps.get("tee_lat") or COURSE_LAT)
        c_lon = float(hgps.get("green_lon") or hgps.get("tee_lon") or COURSE_LON)
        sat_res = _SAT_COMP(
            data={"lat": c_lat, "lon": c_lon, "active_pin": sat_pin, "markers": markers},
            key=f"rm_sat_{base_green}",
            on_clicked_change=lambda: None,
        )
        clk = getattr(sat_res, "clicked", None)
        if isinstance(clk, dict) and clk.get("ts") and clk["ts"] != ss.get("_rm_sat_ts"):
            ss._rm_sat_ts = clk["ts"]
            msg = record_hole_pin(base_green, clk["pin_type"], clk["lat"], clk["lon"])
            st.success(msg)
            st.rerun()

    with t_json:
        st.caption("Upload or download `mangrove_mountain.json` to share the exact same green coordinates with Rusty's Social Golf & Caddy.")
        up = st.file_uploader("Import mapped course JSON", type=["json"], key="rm_json_up")
        if up is not None and st.button("📥 Load GPS from JSON", key="rm_btn_load_json", width="stretch"):
            ss.mapped_holes = import_shared_course_json(up.getvalue())
            st.success("Loaded mapped holes from JSON.")
            st.rerun()
        st.download_button(
            "⬇️ Download Shared Course JSON",
            data=export_shared_course_json(ss.mapped_holes, tee),
            file_name="mangrove_mountain_mapped.json",
            mime="application/json",
            width="stretch",
        )
