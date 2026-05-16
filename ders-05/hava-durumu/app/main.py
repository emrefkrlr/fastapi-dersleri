from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.database import settings
from app.models import GeocodingHata, HavaDurumuHata
from app.services.geocoding import sehir_koordinat_al
from app.services.weather import hava_durumu_al
from app.services.cache import OnBellek


# ─── Lifespan ─────────────────────────────────────────────────────────────────
#
# Eski yöntem (deprecated):
#   @app.on_event("startup") / @app.on_event("shutdown")
#
# Yeni yöntem (FastAPI 0.93+): @asynccontextmanager ile lifespan
#
# Lifespan ne işe yarar?
# Uygulama başlarken yapılması gereken şeyler:
#   - HTTP client oluştur (bağlantı havuzu hazır olsun)
#   - Cache nesnesi oluştur
#   - Veritabanı bağlantısını aç (bu projede yok)
#
# Uygulama kapanırken:
#   - HTTP client'ı kapat (açık bağlantılar düzgünce kapansın)
#   - Kaynakları serbest bırak
#
# yield'den önce = startup, yield'den sonra = shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Uygulama başlarken bir kez çalışır
    http_client = httpx.AsyncClient()
    onbellek = OnBellek(ttl_saniye=settings.cache_ttl_saniye)

    # app.state: Uygulama boyunca paylaşılan global alan
    app.state.http_client = http_client
    app.state.onbellek = onbellek

    yield   # ← Uygulama burada çalışır

    # Shutdown: Uygulama kapanırken bir kez çalışır
    await http_client.aclose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
templates = Jinja2Templates(directory="templates")


# ─── Route'lar ────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def anasayfa(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.post("/ara", response_class=HTMLResponse)
async def hava_ara(
    request: Request,
    sehir: str = Form(...),
):
    """
    Kullanıcının girdiği şehri al, hava durumunu çek, göster.

    app.state üzerinden paylaşılan nesnelere eriş:
    - http_client: Bağlantı havuzu hazır AsyncClient
    - onbellek: Tekrar sorgularda API'ye gitme
    """
    sehir = sehir.strip()

    if not sehir:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"hata": "Lütfen bir şehir adı girin."}
        )

    # Cache anahtarı: şehri küçük harfe normalize et
    cache_anahtari = sehir.lower()

    # Cache'de var mı?
    onbellek: OnBellek = request.app.state.onbellek
    cachelenmis = onbellek.al(cache_anahtari)

    if cachelenmis:
        return templates.TemplateResponse(
            request=request,
            name="hava.html",
            context={"hava": cachelenmis, "cache_hit": True}
        )

    # Cache'de yok — API'den çek
    http_client: httpx.AsyncClient = request.app.state.http_client

    try:
        # Önce koordinat al, sonra hava durumu
        # Bu iki işlem sıralı — koordinat olmadan hava durumu alınamaz
        koordinat = await sehir_koordinat_al(sehir, http_client)
        hava = await hava_durumu_al(koordinat, http_client)

    except GeocodingHata as e:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"hata": str(e)}
        )
    except HavaDurumuHata as e:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"hata": str(e)}
        )

    # Cache'e kaydet
    onbellek.kaydet(cache_anahtari, hava)

    return templates.TemplateResponse(
        request=request,
        name="hava.html",
        context={"hava": hava, "cache_hit": False}
    )


@app.get("/coklu", response_class=HTMLResponse)
async def coklu_sehir_demo(request: Request):
    """
    asyncio.gather örneği: Birden fazla şehri paralel sorgular.
    Bu endpoint sadece demo amaçlı — async gücünü göstermek için.
    """
    import asyncio

    sehirler = ["Istanbul", "London", "Tokyo", "New York"]
    http_client: httpx.AsyncClient = request.app.state.http_client
    onbellek: OnBellek = request.app.state.onbellek

    async def tek_sehir_al(sehir: str):
        """
        Tek şehir için koordinat + hava durumu çeker.
        Hata olursa None döner — diğer şehirler etkilenmesin.
        """
        cache_anahtari = sehir.lower()
        cachelenmis = onbellek.al(cache_anahtari)
        if cachelenmis:
            return cachelenmis

        try:
            koordinat = await sehir_koordinat_al(sehir, http_client)
            hava = await hava_durumu_al(koordinat, http_client)
            onbellek.kaydet(cache_anahtari, hava)
            return hava
        except Exception:
            return None

    # asyncio.gather: Tüm coroutine'leri aynı anda başlatır
    # return_exceptions=True: Biri hata verse diğerleri devam eder
    sonuclar = await asyncio.gather(
        *[tek_sehir_al(s) for s in sehirler],
        return_exceptions=True
    )

    # None ve exception'ları filtrele
    havalar = [s for s in sonuclar if s and not isinstance(s, Exception)]

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"coklu_havalar": havalar}
    )