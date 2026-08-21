import os
import requests
import json
import psycopg2
import psycopg2.extras
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from shapely.geometry import shape, Point
from typing import Optional, Dict, List
from scoring import PROFILE_WEIGHTS, CATEGORY_IDEAL, calculate_category_score, calculate_global_score, generate_gap_analysis

app = FastAPI(title="15-Minute City Jakarta API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

CATEGORIES = ["pangan", "kesehatan", "pendidikan", "rth", "transportasi", "olahraga", "layanan_publik"]
DATABASE_URL = os.getenv("DATABASE_URL")
ORS_API_KEY = os.getenv("ORS_API_KEY")
ORS_ENDPOINT = "https://api.openrouteservice.org/v2/isochrones"

def get_db_connection():
    return psycopg2.connect(DATABASE_URL)

def fetch_isochrone(lat: float, lon: float, mode: str, minutes: int = 15) -> dict:
    profile_map = {
        "walking": "foot-walking",
        "cycling": "cycling-regular",
        "driving": "driving-car"
    }
    profile = profile_map.get(mode, "foot-walking")
    headers = {"Authorization": ORS_API_KEY}
    payload = {
        "locations": [[lon, lat]],
        "range": [minutes * 60],
        "range_type": "time",
        "attributes": ["area"]
    }
    try:
        response = requests.post(
            f"{ORS_ENDPOINT}/{profile}",
            json=payload,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal menghitung isochrone: {str(e)}")

def get_pois_in_polygon(polygon_geojson: dict) -> Dict[str, list]:
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    query = """
        SELECT id, name, category, subcategory, tags, ST_AsGeoJSON(geom) as geojson
        FROM pois
        WHERE ST_Intersects(geom, ST_GeomFromGeoJSON(%s))
    """
    cur.execute(query, (json.dumps(polygon_geojson),))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    pois_by_category = {cat: [] for cat in CATEGORIES}
    for row in rows:
        cat = row['category']
        if cat in pois_by_category:
            pois_by_category[cat].append({
                "id": row['id'],
                "name": row['name'],
                "subcategory": row['subcategory'],
                "tags": row['tags'],
                "geojson": json.loads(row['geojson'])
            })
    return pois_by_category

def custom_weights_from_query(custom_weights: Optional[str]) -> Optional[Dict[str, float]]:
    if not custom_weights:
        return None
    try:
        weights = json.loads(custom_weights)
        if set(weights.keys()) != set(CATEGORIES) or abs(sum(weights.values()) - 1.0) > 0.01:
            raise ValueError
        return weights
    except:
        raise HTTPException(status_code=400, detail="Format custom_weights tidak valid. Harus JSON dengan key semua kategori dan total 1.")

@app.get("/api/score")
async def get_score(
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    mode: str = Query("walking", regex="^(walking|cycling|driving)$"),
    profile: str = Query("pekerja", regex="^(pekerja|lansia|pelajar|ibu_rumah_tangga)$"),
    custom_weights: Optional[str] = Query(None, description="JSON string bobot custom"),
    minutes: int = Query(15, description="Radius waktu menit")
):
    weights = custom_weights_from_query(custom_weights) or PROFILE_WEIGHTS.get(profile)
    if not weights:
        raise HTTPException(status_code=400, detail="Profil tidak dikenal")

    iso = fetch_isochrone(lat, lon, mode, minutes)
    features = iso.get("features", [])
    if not features:
        raise HTTPException(status_code=500, detail="Tidak ada poligon isochrone")
    polygon_geojson = features[0]["geometry"]

    pois = get_pois_in_polygon(polygon_geojson)

    category_scores = {}
    category_counts = {}
    for cat in CATEGORIES:
        count = len(pois[cat])
        category_counts[cat] = count
        score = calculate_category_score(count, CATEGORY_IDEAL[cat])
        category_scores[cat] = score

    global_score = calculate_global_score(category_scores, weights)
    gaps = generate_gap_analysis(category_scores)

    return {
        "global_score": global_score,
        "category_scores": category_scores,
        "category_counts": category_counts,
        "weights_used": weights,
        "isochrone": polygon_geojson,
        "pois": pois,
        "gap_analysis": gaps
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))