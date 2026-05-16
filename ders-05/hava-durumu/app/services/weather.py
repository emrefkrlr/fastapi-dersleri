import httpx
from app.models import Koordinat, HavaDurumuYanit, HavaDurumuHata


OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# WMO hava kodu → Türkçe açıklama + emoji
# Sihirli sayıları sabit olarak tanımlamak — magic number yok
WMO_KODLARI: dict[int, tuple[str, str]] = {
    0:  ("Açık", "☀️"),
    1:  ("Çoğunlukla Açık", "🌤️"),
    2:  ("Parçalı Bulutlu", "⛅"),
    3:  ("Bulutlu", "☁️"),
    45: ("Sisli", "🌫️"),
    48: ("Kırağılı Sis", "🌫️"),
    51: ("Hafif Çisenti", "🌦️"),
    53: ("Orta Çisenti", "🌦️"),
    55: ("Yoğun Çisenti", "🌧️"),
    61: ("Hafif Yağmur", "🌧️"),
    63: ("Orta Yağmur", "🌧️"),
    65: ("Şiddetli Yağmur", "🌧️"),
    71: ("Hafif Kar", "🌨️"),
    73: ("Orta Kar", "❄️"),
    75: ("Yoğun Kar", "❄️"),
    80: ("Hafif Sağanak", "🌦️"),
    81: ("Orta Sağanak", "🌧️"),
    82: ("Şiddetli Sağanak", "⛈️"),
    95: ("Fırtına", "⛈️"),
    99: ("Dolu ile Fırtına", "⛈️"),
}

VARSAYILAN_DURUM = ("Bilinmiyor", "🌡️")


def wmo_kod_coz(kod: int) -> tuple[str, str]:
    """
    WMO hava kodunu Türkçe açıklama ve emojiye çevirir.
    Bilinmeyen kod gelirse varsayılan döner.
    """
    return WMO_KODLARI.get(kod, VARSAYILAN_DURUM)


async def hava_durumu_al(
    koordinat: Koordinat,
    http_client: httpx.AsyncClient
) -> HavaDurumuYanit:
    """
    Open-Meteo'dan anlık hava durumu çeker.
    """
    params = {
        "latitude": koordinat.enlem,
        "longitude": koordinat.boylam,
        "current": [
            "temperature_2m",
            "apparent_temperature",
            "relative_humidity_2m",
            "wind_speed_10m",
            "weather_code",
        ],
        "wind_speed_unit": "kmh",
        "timezone": "auto",
    }

    try:
        yanit = await http_client.get(
            OPEN_METEO_URL,
            params=params,
            timeout=10.0
        )
        yanit.raise_for_status()
        veri = yanit.json()

    except httpx.TimeoutException:
        raise HavaDurumuHata("Hava durumu servisi zaman aşımına uğradı")
    except httpx.HTTPStatusError as e:
        raise HavaDurumuHata(f"Hava durumu API hatası: {e.response.status_code}")
    except Exception as e:
        raise HavaDurumuHata(f"Hava durumu bağlantı hatası: {str(e)}")

    anlık = veri.get("current", {})
    durum, ikon = wmo_kod_coz(anlık.get("weather_code", -1))

    return HavaDurumuYanit(
        sehir=koordinat.sehir_adi,
        ulke=koordinat.ulke,
        sicaklik=round(anlık.get("temperature_2m", 0), 1),
        hissedilen=round(anlık.get("apparent_temperature", 0), 1),
        nem=anlık.get("relative_humidity_2m", 0),
        ruzgar_hizi=round(anlık.get("wind_speed_10m", 0), 1),
        durum=durum,
        durum_ikonu=ikon,
        enlem=koordinat.enlem,
        boylam=koordinat.boylam,
    )