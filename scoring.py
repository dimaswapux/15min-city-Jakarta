import math
from typing import Dict, List

PROFILE_WEIGHTS = {
    "pekerja": {
        "pangan": 0.20, "kesehatan": 0.15, "pendidikan": 0.05,
        "rth": 0.10, "transportasi": 0.30, "olahraga": 0.10, "layanan_publik": 0.10
    },
    "lansia": {
        "pangan": 0.15, "kesehatan": 0.30, "pendidikan": 0.05,
        "rth": 0.20, "transportasi": 0.10, "olahraga": 0.10, "layanan_publik": 0.10
    },
    "pelajar": {
        "pangan": 0.10, "kesehatan": 0.05, "pendidikan": 0.30,
        "rth": 0.15, "transportasi": 0.25, "olahraga": 0.10, "layanan_publik": 0.05
    },
    "ibu_rumah_tangga": {
        "pangan": 0.25, "kesehatan": 0.15, "pendidikan": 0.20,
        "rth": 0.10, "transportasi": 0.10, "olahraga": 0.05, "layanan_publik": 0.15
    }
}

CATEGORY_IDEAL = {
    "pangan": 5,
    "kesehatan": 3,
    "pendidikan": 3,
    "rth": 2,
    "transportasi": 3,
    "olahraga": 2,
    "layanan_publik": 4
}

def calculate_category_score(count: int, ideal: int) -> float:
    if count == 0:
        return 0.0
    score = min(9.5, 9.5 * math.log(count + 1) / math.log(ideal + 1))
    return round(score, 1)

def calculate_global_score(category_scores: Dict[str, float], weights: Dict[str, float]) -> float:
    total = 0.0
    for cat, score in category_scores.items():
        total += score * weights.get(cat, 0.0)
    global_score = (total / sum(weights.values())) * 10
    return round(global_score, 1)

def generate_gap_analysis(category_scores: Dict[str, float]) -> List[str]:
    gaps = []
    if category_scores["rth"] < 3:
        gaps.append("Belum ada taman atau ruang terbuka hijau dalam radius 15 menit. Taman terdekat mungkin lebih jauh.")
    if category_scores["pangan"] < 5:
        gaps.append("Akses pangan terbatas: minim warung, pasar, atau supermarket dalam jangkauan.")
    if category_scores["kesehatan"] < 4:
        gaps.append("Fasilitas kesehatan (puskesmas, apotek, klinik) kurang memadai dalam radius ini.")
    if category_scores["transportasi"] < 4:
        gaps.append("Tidak ada halte TransJakarta/MRT/LRT dalam jarak 15 menit. Akses transportasi umum rendah.")
    if category_scores["pendidikan"] < 4:
        gaps.append("Sekolah atau fasilitas pendidikan tidak tersedia dalam radius 15 menit.")
    if category_scores["olahraga"] < 3:
        gaps.append("Tidak ada fasilitas olahraga/rekreasi dalam jangkauan 15 menit.")
    if not gaps:
        gaps.append("Lingkungan ini sudah cukup lengkap untuk kebutuhan harian dalam 15 menit.")
    return gaps