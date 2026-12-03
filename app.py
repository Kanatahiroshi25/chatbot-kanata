import os
import re

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from google import genai

load_dotenv()

app = Flask(__name__)

# API key dibaca dari file .env (variabel GEMINI_API_KEY).
# Client dibuat malas (lazy) supaya halaman web tetap bisa dibuka
# walaupun API key belum diisi - pesan error baru muncul saat chat dipakai.
_client = None


def get_client():
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None
        _client = genai.Client(api_key=api_key)
    return _client


# ---------------------------------------------------------------------------
# Fitur cuaca real-time via Open-Meteo (gratis, tanpa API key).
# Gemini sendiri tidak punya data real-time, jadi pertanyaan cuaca
# dijawab dari data cuaca beneran, bukan ditebak oleh model.
# ---------------------------------------------------------------------------

WMO_DESCRIPTIONS = {
    0: "Cerah",
    1: "Sebagian besar cerah",
    2: "Berawan sebagian",
    3: "Mendung",
    45: "Berkabut",
    48: "Berkabut",
    51: "Gerimis ringan",
    53: "Gerimis",
    55: "Gerimis lebat",
    61: "Hujan ringan",
    63: "Hujan sedang",
    65: "Hujan lebat",
    66: "Hujan beku ringan",
    67: "Hujan beku lebat",
    71: "Salju ringan",
    73: "Salju sedang",
    75: "Salju lebat",
    77: "Butiran salju",
    80: "Hujan lokal ringan",
    81: "Hujan lokal sedang",
    82: "Hujan lokal lebat",
    85: "Salju lokal ringan",
    86: "Salju lokal lebat",
    95: "Badai petir",
    96: "Badai petir dengan hujan es ringan",
    99: "Badai petir dengan hujan es lebat",
}


def extract_weather_place(message: str):
    """Kembalikan nama tempat dari pertanyaan cuaca, atau None bila tidak ada."""
    lower = message.lower()
    if "cuaca" not in lower:
        return None
    match = re.search(r"\bdi\s+(.+)", lower)
    if match:
        place = match.group(1).strip(" ?!.")
        place = re.sub(r"^(kota|kabupaten|kab\.?)\s+", "", place)
        return place or None
    return ""  # pertanyaan cuaca, tapi tempatnya tidak disebut


def _get_json(url, params):
    """GET JSON dengan 3x percobaan - koneksi ke API cuaca kadang putus."""
    last_error = None
    for _ in range(3):
        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:  # noqa: PERF203 - retry sederhana
            last_error = e
    raise last_error


def get_weather_reply(place: str):
    """Ambil cuaca saat ini + ramalan hari ini dari Open-Meteo."""
    geo = _get_json(
        "https://geocoding-api.open-meteo.com/v1/search",
        {"name": place, "count": 1, "language": "id", "format": "json"},
    )
    results = geo.get("results")
    if not results:
        return None
    loc = results[0]

    data = _get_json(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": loc["latitude"],
            "longitude": loc["longitude"],
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto",
        },
    )
    cur = data["current"]
    daily = data["daily"]
    desc = WMO_DESCRIPTIONS.get(cur["weather_code"], "Tidak diketahui")
    region = ", ".join(
        x for x in [loc.get("admin1"), loc.get("country")] if x
    )
    lines = [
        f"**Cuaca di {loc['name']}** ({region}) saat ini:",
        f"- Kondisi: {desc}",
        f"- Suhu: {cur['temperature_2m']}°C (terasa {cur['apparent_temperature']}°C)",
        f"- Kelembapan: {cur['relative_humidity_2m']}%",
        f"- Angin: {cur['wind_speed_10m']} km/jam",
        f"- Hari ini: {daily['temperature_2m_min'][0]}°C - {daily['temperature_2m_max'][0]}°C",
    ]
    rain_chance = (daily.get("precipitation_probability_max") or [None])[0]
    if rain_chance is not None:
        lines.append(f"- Peluang hujan: {rain_chance}%")
    lines.append("")
    lines.append("Sumber: Open-Meteo (data real-time)")
    return "\n".join(lines)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    prompt = (data.get("message") or "").strip()
    if not prompt:
        return jsonify({"reply": "Pesan kosong, silakan ketik pertanyaan dulu ya."}), 400

    # Pertanyaan cuaca dijawab dari data real-time, bukan oleh Gemini.
    place = extract_weather_place(prompt)
    if place is not None:
        if not place:
            return jsonify({
                "reply": "Cuaca di kota mana yang mau kamu cek? "
                         "Contoh: \"cuaca hari ini di Jombang\""
            })
        try:
            reply = get_weather_reply(place)
            if reply:
                return jsonify({"reply": reply})
            return jsonify({
                "reply": f"Maaf, tempat \"{place}\" tidak ditemukan. "
                         "Coba nama kota lain ya."
            })
        except requests.RequestException:
            app.logger.exception("Open-Meteo error")
            # Lanjut ke Gemini di bawah sebagai cadangan.

    client = get_client()
    if client is None:
        return jsonify({
            "reply": "Server belum dikonfigurasi: GEMINI_API_KEY belum diisi di file .env."
        }), 500

    try:
        res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        return jsonify({"reply": res.text})
    except Exception as e:  # noqa: BLE001 - tampilkan pesan ramah ke pengguna
        app.logger.exception("Gemini API error")
        return jsonify({
            "reply": f"Maaf, terjadi kesalahan saat menghubungi Gemini API: {e}"
        }), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
