import httpx
from app.models import Koordinat, GeocodingHata


# Nominatim politikası: User-Agent zorunlu
# Kendi uygulama adın ve iletişim bilgin olmalı
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "hava-durumu-uygulamasi/1.0 (egitim-projesi)"


async def sehir_koordinat_al(
    sehir: str,
    http_client: httpx.AsyncClient
) -> Koordinat:
    """
    Şehir adını Open-Meteo için koordinata çevirir.

    Parametreler:
        sehir: Kullanıcının girdiği şehir adı
        http_client: Dışarıdan enjekte edilen AsyncClient
                     (her seferinde yeni client açmak yerine paylaş)

    Neden http_client dışarıdan geliyor?
    Connection pooling: Aynı client birden fazla istek yapabilir.
    Her fonksiyon çağrısında yeni client açmak bağlantıları israf eder.
    """
    params = {
        "q": sehir,
        "format": "json",
        "limit": 1,
        "addressdetails": 1,
    }

    headers = {"User-Agent": USER_AGENT}

    try:
        yanit = await http_client.get(
            NOMINATIM_URL,
            params=params,
            headers=headers,
            timeout=10.0    # 10 saniye bekle, sonra vazgeç
        )
        yanit.raise_for_status()   # 4xx/5xx → exception fırlat
        veri = yanit.json()

    except httpx.TimeoutException:
        raise GeocodingHata(f"'{sehir}' için geocoding zaman aşımına uğradı")
    except httpx.HTTPStatusError as e:
        raise GeocodingHata(f"Geocoding API hatası: {e.response.status_code}")
    except Exception as e:
        raise GeocodingHata(f"Geocoding bağlantı hatası: {str(e)}")

    # Sonuç boşsa şehir bulunamadı
    if not veri:
        raise GeocodingHata(
            f"'{sehir}' bulunamadı. Şehir adını kontrol edin."
        )

    ilk_sonuc = veri[0]
    adres = ilk_sonuc.get("address", {})

    return Koordinat(
        enlem=float(ilk_sonuc["lat"]),
        boylam=float(ilk_sonuc["lon"]),
        sehir_adi=(
            adres.get("city")
            or adres.get("town")
            or adres.get("village")
            or ilk_sonuc.get("display_name", sehir).split(",")[0]
        ),
        ulke=adres.get("country", ""),
    )