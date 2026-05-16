# Ders 2 — Tailwind CSS + HTMX ile Modern Arayüz

> **Seviye:** Orta | **Süre:** 3-5 saat | **Proje:** Ders 1'deki URL kısaltıcıya web arayüzü
>
> ⚠️ **Versiyon notu:** Tüm versiyonlar Mayıs 2025 itibarıyla resmi kaynaklardan kontrol edilmiştir.
> - HTMX: `2.0.10` — [htmx.org](https://htmx.org) ve [GitHub](https://github.com/bigskysoftware/htmx/releases)
> - Tailwind: `@4` (browser CDN) — [tailwindcss.com/docs/installation/play-cdn](https://tailwindcss.com/docs/installation/play-cdn)
> - Jinja2: `3.1.6` — [pypi.org/project/Jinja2](https://pypi.org/project/Jinja2/)

---

## Ders 1'den Gelen Sorularının Cevapları

Geçen derste iyi sorular sordun. Cevaplar hem o dersi pekiştirecek hem de bu dersin temelini atacak.

---

### Soru 1: SQLite thread kısıtlaması nedir?

`check_same_thread=False` yazdık ama ne yaptığını açıklamadım.

**Önce thread nedir:** Bir program çalışırken aynı anda birden fazla iş yapabilir. Her iş bir "thread" üzerinde çalışır. Bir web sunucusu, aynı anda birden fazla kullanıcının isteğini karşılamak için birden fazla thread kullanır.

**SQLite'ın kısıtlaması:** SQLite veritabanı dosya tabanlıdır. Tasarımı gereği, veritabanını açan thread'den başka bir thread'in aynı bağlantıyı kullanmasına izin vermez. Yani şu olursa hata verir:

```
Thread A veritabanını açtı → bağlantı Thread A'ya ait
Thread B aynı bağlantıyı kullanmak istedi → HATA!
```

**`check_same_thread=False` ne yapar:** Bu kontrolü devre dışı bırakır. "Farklı thread'ler bu bağlantıyı kullanabilir" demiş oluruz.

**Neden güvenli?** Biz zaten her istek için ayrı bir `Session` oluşturuyoruz (`SessionLocal()`). Paylaşılan tek bir bağlantı üzerinden yarış koşulu yaratmıyoruz — her istek kendi session'ını alıp bitince kapatıyor.

**Ne zaman `True` bırakırız?** Tek thread'li basit bir script yazıyorsan bırakabilirsin. Web uygulamalarında her zaman `False` yap.

---

### Soru 2: `__repr__` ne yapıyor?

```python
def __repr__(self) -> str:
    return f"<KisaURL kod={self.kod} url={self.orijinal_url[:30]}...>"
```

`__repr__` Python'un "temsil" metodudur. Bir nesneyi Python konsolunda veya debug sırasında yazdırdığında ne görüneceğini belirler.

```python
# __repr__ olmadan:
kayit = db.query(KisaURL).first()
print(kayit)
# <app.models.KisaURL object at 0x10a3f2d90>  ← hiçbir şey anlatmıyor

# __repr__ ile:
print(kayit)
# <KisaURL kod=aB3xK9 url=https://www.google.com/search?...>  ← anlamlı
```

`[:30]` URL'nin ilk 30 karakterini alır — çok uzun URL'ler konsolu kirletmesin diye.

Üretim kodunda şart değil ama debug yaparken çok işe yarar. Django'da `__str__` ile aynı fikir. **Yaz, alışkanlık edin.**

---

### Soru 3: DB session süresi var mı?

Süreli değil, **kapsam tabanlı (scope-based)**. "Bu istek başladığında aç, bittiğinde kapat" mantığıyla çalışıyor.

```python
def get_db():
    db = SessionLocal()   # ← istek gelince session açılır
    try:
        yield db          # ← burada request fonksiyonuna verilir, iş yapılır
    finally:
        db.close()        # ← istek bitti, session kapatılır
```

Zaman aşımı değil, **yaşam döngüsü** bu. Bir istek 0.1 saniye de sürebilir, 30 saniye de — session o boyunca açık kalır.

Güvenlik boyutu şu: Her istek kendi session'ını alır. Bir kullanıcının session'ı başka kullanıcının verisini göremez. "Güvenlik için mi?" sorusuna cevap: Doğrudan güvenlik değil, **izolasyon** için. Yan etkisi güvenlik de sağlaması.

---

### Soru 4: `Depends()` tam olarak ne yapıyor?

Bu FastAPI'nin en güçlü özelliklerinden biri. Önce Django ile karşılaştıralım:

**Django'da:**
```python
def view(request):
    # request.user, request.session vs. her zaman geliyor
    # Bunları "enjekte etmek" için middleware yazıyorsun
    # Middleware yazısını değiştirince her view etkileniyor
```

**FastAPI'de:**
```python
def url_kisalt(istek: URLOlusturIstek, db: Session = Depends(get_db)):
    # db parametresi Depends(get_db) ile geliyor
    # "Bu parametreyi bana sen ver, get_db fonksiyonunu çağırarak" diyoruz
```

`Depends(get_db)` şunu yapar:
1. `url_kisalt` fonksiyonu çağrılmadan önce `get_db()` çalıştırılır
2. `get_db()` bir `Session` döner (yield eder)
3. Bu Session `db` parametresine atanır
4. `url_kisalt` çalışır
5. İşlem bitince `get_db()`'nin `finally` bloğu çalışır, session kapanır

**Neden bu iyi?**

```python
# Senaryo: Tüm route'lara admin kontrolü eklemek istiyorsun

def admin_kontrol(token: str = Header()):
    if token != "gizli":
        raise HTTPException(status_code=403)
    return True

# Sadece bu route admin erişimli olsun:
@app.get("/admin/panel")
def admin_panel(yetkili: bool = Depends(admin_kontrol)):
    return {"panel": "veriler"}

# Bu route herkese açık kalsın:
@app.get("/acik")
def acik_route():
    return {"herkes": "girebilir"}
```

Middleware'de bunu yapmak için tüm path'leri kontrol etmen gerekirdi. `Depends()` ile sadece istediğin route'a ekliyorsun. Test yazarken de `Depends`'i kolayca "mock" edebilirsin.

**Özet:** `Depends()` = "Bu parametreyi sen hesapla, bana ver, ama benim kodum temiz kalsın."

---

## Bu Derste Ne Öğreneceksin?

- Tailwind CSS mantığı: neden class bazlı CSS devrim niteliğinde
- HTMX mantığı: HTML'e süper güç vermek
- Jinja2 ile FastAPI'de HTML template'leri
- HTMX + FastAPI ile sayfa yenilemeden veri güncelleme
- Template inheritance (ana şablon / parça şablon ayrımı)

---

## Teknolojileri Tanıyalım

### Tailwind CSS — "Utility First" Yaklaşımı

Geleneksel CSS'te şöyle yazarsın:

```css
/* style.css */
.kart {
    background-color: white;
    border-radius: 8px;
    padding: 16px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}
```

```html
<div class="kart">...</div>
```

Tailwind'de şöyle yazarsın:

```html
<div class="bg-white rounded-lg p-4 shadow-md">...</div>
```

**Neden daha iyi?**

1. CSS dosyasına gidip gelmiyorsun — HTML'de görüyorsun ne olduğunu
2. "Bu class nerede kullanılıyor?" diye arama yapmıyorsun
3. Tasarım tutarlı kalıyor — `p-4` her yerde 16px, rastgele değil

**Akıl yürütme:** Sınıf adı ne anlama geliyor?

```
bg-white     → background: white
text-gray-600 → color: (gri tonlaması) 600
p-4          → padding: 1rem (16px)
px-4         → padding-left + padding-right: 1rem
py-2         → padding-top + padding-bottom: 0.5rem
rounded-lg   → border-radius: 0.5rem
shadow-md    → box-shadow: orta seviye gölge
flex         → display: flex
items-center → align-items: center
gap-2        → gap: 0.5rem
hover:bg-blue-600 → hover durumunda arka plan mavi-600
```

### HTMX — "Hypermedia As The Engine"

Normal web'de bir butona tıklayınca iki şey olabilir:
1. Sayfa yenilenir (tam sayfa yükleme)
2. JavaScript çalışır, DOM'u günceller

HTMX ile üçüncü bir seçenek var:
3. **HTML attribute'ları ile AJAX isteği at, dönen HTML'i sayfaya yerleştir**

```html
<!-- Tıklayınca /kisalt'a POST isteği at,
     dönen HTML'i #sonuc elementinin içine koy -->
<button hx-post="/kisalt"
        hx-target="#sonuc"
        hx-swap="innerHTML">
    Kısalt
</button>

<div id="sonuc"></div>
```

Tek satır JavaScript yok. Sunucu HTML döndürüyor, HTMX onu yerleştiriyor.

---

## Proje Yapısı (Ders 1'e Eklenenler)

```
url-kisaltici/
├── app/
│   ├── main.py           ← Yeni route'lar eklenecek
│   ├── models.py         ← Değişmeyecek
│   ├── schemas.py        ← Değişmeyecek
│   ├── database.py       ← Değişmeyecek
│   └── utils.py          ← Değişmeyecek
│
├── templates/            ← YENİ — Jinja2 HTML şablonları
│   ├── base.html         ← Ana şablon (header, footer, CDN linkleri)
│   ├── index.html        ← Ana sayfa (form + liste)
│   └── partials/         ← HTMX'in getireceği parça HTML'ler
│       ├── url_satiri.html   ← Tek URL satırı
│       └── hata.html         ← Hata mesajı
│
├── Dockerfile            ← Değişmeyecek
├── docker-compose.yml    ← Değişmeyecek
└── requirements.txt      ← Jinja2 eklenecek
```

**Klasörü oluştur:**

```bash
mkdir -p templates/partials
touch templates/base.html templates/index.html
touch templates/partials/url_satiri.html templates/partials/hata.html
```

---

## Güncel Paket Versiyonları

`requirements.txt` dosyasına Jinja2 ekle:

```
fastapi[standard]==0.115.12
sqlalchemy==2.0.40
pydantic-settings==2.9.1
jinja2==3.1.6
```

> Jinja2 aslında `fastapi[standard]` ile zaten geliyor. Ama projenin neye bağlı olduğunu açıkça görmek için `requirements.txt`'e yazmak iyi pratik.

---

## Template'ler

### `templates/base.html` — Ana Şablon

Tüm sayfaların paylaştığı iskelet. Tailwind ve HTMX CDN'leri burada:

```html
<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}URL Kısaltıcı{% endblock %}</title>

    <!--
        Tailwind v4 Browser CDN.
        Resmi dokümantasyondan: tailwindcss.com/docs/installation/play-cdn
        NOT: Bu CDN sadece geliştirme içindir.
        Production'da Tailwind CLI ile derlenmiş CSS kullanılır (Ders 8'de).
    -->
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>

    <!--
        HTMX 2.0.10 — resmi site: htmx.org
        integrity hash: resmi GitHub repo'sundan alındı.
    -->
    <script src="https://cdn.jsdelivr.net/npm/htmx.org@2.0.10/dist/htmx.min.js"
            integrity="sha384-H5SrcfygHmAuTDZphMHqBJLc3FhssKjG7w/CeCpFReSfwBWDTKpkzPP8c+cLsK+V"
            crossorigin="anonymous"></script>
</head>
<body class="bg-gray-50 min-h-screen">

    <!-- Navbar -->
    <nav class="bg-white border-b border-gray-200 px-6 py-4">
        <div class="max-w-3xl mx-auto flex items-center justify-between">
            <a href="/" class="text-xl font-bold text-blue-600">🔗 Kısalt</a>
            <span class="text-sm text-gray-500">URL Kısaltıcı</span>
        </div>
    </nav>

    <!-- Ana içerik -->
    <main class="max-w-3xl mx-auto px-6 py-10">
        {% block content %}{% endblock %}
    </main>

</body>
</html>
```

**Jinja2 temel sözdizimi:**

```
{% block isim %}...{% endblock %}  → Alt şablonların doldurabileceği alan
{{ degisken }}                     → Değişken yazdır
{% if kosul %}...{% endif %}       → Koşul
{% for item in liste %}...{% endfor %} → Döngü
```

---

### `templates/index.html` — Ana Sayfa

```html
{% extends "base.html" %}

{% block title %}URL Kısaltıcı{% endblock %}

{% block content %}

<!-- URL Kısaltma Formu -->
<div class="bg-white rounded-2xl shadow-sm border border-gray-100 p-8 mb-8">
    <h1 class="text-2xl font-bold text-gray-800 mb-2">URL Kısalt</h1>
    <p class="text-gray-500 mb-6">Uzun URL'leri kısa ve paylaşılabilir hale getir.</p>

    <!--
        HTMX açıklaması:
        hx-post="/ui/kisalt"   → Forma POST isteği at
        hx-target="#sonuc"     → Dönen HTML'i #sonuc div'ine koy
        hx-swap="innerHTML"    → div'in içini değiştir
        hx-indicator="#yukleniyor" → İstek süresince #yukleniyor'u göster
    -->
    <form hx-post="/ui/kisalt"
          hx-target="#sonuc"
          hx-swap="innerHTML"
          hx-indicator="#yukleniyor"
          class="flex gap-3">

        <input type="url"
               name="url"
               placeholder="https://uzun-bir-url.com/cok/uzun/yol"
               required
               class="flex-1 border border-gray-300 rounded-lg px-4 py-3
                      text-gray-700 placeholder-gray-400
                      focus:outline-none focus:ring-2 focus:ring-blue-500
                      focus:border-transparent transition-all">

        <button type="submit"
                class="bg-blue-600 hover:bg-blue-700 text-white
                       px-6 py-3 rounded-lg font-medium
                       transition-colors cursor-pointer">
            Kısalt
        </button>
    </form>

    <!-- Yükleniyor göstergesi -->
    <div id="yukleniyor" class="htmx-indicator mt-4 text-blue-500 text-sm">
        ⏳ Kısaltılıyor...
    </div>

    <!-- HTMX'in sonucu buraya koyacak -->
    <div id="sonuc" class="mt-4"></div>
</div>

<!-- Kısaltılmış URL'ler Listesi -->
<div>
    <h2 class="text-lg font-semibold text-gray-700 mb-4">Son Kısaltmalar</h2>

    <!--
        hx-get="/ui/liste"    → Sayfa yüklenince GET isteği at
        hx-trigger="load"     → Tetikleyici: sayfa yüklenme
        hx-swap="innerHTML"   → İçini dönen HTML ile değiştir
    -->
    <div id="url-listesi"
         hx-get="/ui/liste"
         hx-trigger="load"
         hx-swap="innerHTML"
         class="space-y-3">
        <p class="text-gray-400 text-sm">Yükleniyor...</p>
    </div>
</div>

{% endblock %}
```

---

### `templates/partials/url_satiri.html` — Tek URL Satırı

Bu template, her URL kısaltma işleminden sonra ve liste güncellemesinde kullanılacak:

```html
<div class="bg-white rounded-xl border border-gray-100 p-4 flex items-center gap-4">

    <!-- Sol: Kısa URL bilgisi -->
    <div class="flex-1 min-w-0">
        <a href="{{ kayit.kisa_url }}"
           target="_blank"
           class="text-blue-600 font-mono font-medium hover:underline text-sm">
            {{ kayit.kisa_url }}
        </a>
        <p class="text-gray-400 text-xs mt-1 truncate">{{ kayit.orijinal_url }}</p>
    </div>

    <!-- Sağ: Tıklama sayısı -->
    <div class="text-center shrink-0">
        <span class="text-2xl font-bold text-gray-700">{{ kayit.tiklama_sayisi }}</span>
        <p class="text-xs text-gray-400">tıklama</p>
    </div>

    <!-- Kopyala butonu -->
    <button onclick="navigator.clipboard.writeText('{{ kayit.kisa_url }}')"
            class="text-gray-400 hover:text-blue-600 transition-colors
                   text-sm px-3 py-1 border border-gray-200 rounded-lg
                   hover:border-blue-300 cursor-pointer">
        Kopyala
    </button>

</div>
```

---

### `templates/partials/hata.html` — Hata Mesajı

```html
<div class="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
    ⚠️ {{ mesaj }}
</div>
```

---

## `app/main.py` Güncellemesi

Ders 1'deki `main.py`'ye yeni route'lar ekliyoruz. Mevcut API route'larına dokunmuyoruz:

```python
from fastapi import FastAPI, Depends, HTTPException, status, Request, Form
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import engine, get_db, Base, settings
from app.models import KisaURL
from app.schemas import URLOlusturIstek, URLYanit
from app.utils import benzersiz_kod_uret

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name, version="1.0.0")

# Template engine — Jinja2'ye templates/ klasörünü göster
templates = Jinja2Templates(directory="templates")


# ─── Mevcut API route'ları (Ders 1'den) ───────────────────────────────────────

@app.post("/kisalt", response_model=URLYanit, status_code=status.HTTP_201_CREATED)
def url_kisalt(istek: URLOlusturIstek, db: Session = Depends(get_db)):
    orijinal_url = str(istek.url)
    mevcut = db.query(KisaURL).filter(KisaURL.orijinal_url == orijinal_url).first()
    if mevcut:
        return URLYanit(
            orijinal_url=mevcut.orijinal_url,
            kisa_url=f"{settings.base_url}/{mevcut.kod}",
            kod=mevcut.kod,
            tiklama_sayisi=mevcut.tiklama_sayisi,
            olusturulma_zamani=mevcut.olusturulma_zamani,
        )
    kod = benzersiz_kod_uret(db)
    yeni = KisaURL(orijinal_url=orijinal_url, kod=kod)
    db.add(yeni)
    db.commit()
    db.refresh(yeni)
    return URLYanit(
        orijinal_url=yeni.orijinal_url,
        kisa_url=f"{settings.base_url}/{yeni.kod}",
        kod=yeni.kod,
        tiklama_sayisi=yeni.tiklama_sayisi,
        olusturulma_zamani=yeni.olusturulma_zamani,
    )

@app.get("/istatistik/{kod}", response_model=URLYanit)
def url_istatistik(kod: str, db: Session = Depends(get_db)):
    kayit = db.query(KisaURL).filter(KisaURL.kod == kod).first()
    if not kayit:
        raise HTTPException(status_code=404, detail=f"'{kod}' bulunamadı")
    return URLYanit(
        orijinal_url=kayit.orijinal_url,
        kisa_url=f"{settings.base_url}/{kayit.kod}",
        kod=kayit.kod,
        tiklama_sayisi=kayit.tiklama_sayisi,
        olusturulma_zamani=kayit.olusturulma_zamani,
    )

@app.get("/{kod}")
def url_yonlendir(kod: str, db: Session = Depends(get_db)):
    kayit = db.query(KisaURL).filter(KisaURL.kod == kod).first()
    if not kayit:
        raise HTTPException(status_code=404, detail=f"'{kod}' bulunamadı")
    kayit.tiklama_sayisi += 1
    db.commit()
    return RedirectResponse(url=kayit.orijinal_url, status_code=307)


# ─── YENİ: UI route'ları ──────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def anasayfa(request: Request):
    """
    Ana sayfa — Jinja2 ile HTML döndürür.
    request: FastAPI'nin Request nesnesi — template'e şablona context olarak gönderilmeli.
    """
    return templates.TemplateResponse(
        request=request,
        name="index.html",
    )


@app.post("/ui/kisalt", response_class=HTMLResponse)
def ui_url_kisalt(
    request: Request,
    url: str = Form(...),       # Form(...) = form'dan gelen zorunlu alan
    db: Session = Depends(get_db)
):
    """
    HTMX'ten gelen form gönderimi.
    JSON değil, HTML parçası döndürür.
    Form(...) = HTML form'unda name="url" alanından gelir.
    """
    # Basit URL doğrulama
    if not url.startswith(("http://", "https://")):
        url = "https://" + url  # Kullanıcı protokol yazmayı unutmuş olabilir

    try:
        mevcut = db.query(KisaURL).filter(KisaURL.orijinal_url == url).first()
        if mevcut:
            kayit_yanit = {
                "orijinal_url": mevcut.orijinal_url,
                "kisa_url": f"{settings.base_url}/{mevcut.kod}",
                "tiklama_sayisi": mevcut.tiklama_sayisi,
            }
        else:
            kod = benzersiz_kod_uret(db)
            yeni = KisaURL(orijinal_url=url, kod=kod)
            db.add(yeni)
            db.commit()
            db.refresh(yeni)
            kayit_yanit = {
                "orijinal_url": yeni.orijinal_url,
                "kisa_url": f"{settings.base_url}/{yeni.kod}",
                "tiklama_sayisi": yeni.tiklama_sayisi,
            }

        # Sadece url_satiri.html parçasını döndür, tam sayfa değil
        return templates.TemplateResponse(
            request=request,
            name="partials/url_satiri.html",
            context={"kayit": type("obj", (object,), kayit_yanit)()},
        )

    except Exception:
        return templates.TemplateResponse(
            request=request,
            name="partials/hata.html",
            context={"mesaj": "Geçersiz URL veya bir hata oluştu."},
        )


@app.get("/ui/liste", response_class=HTMLResponse)
def ui_liste(request: Request, db: Session = Depends(get_db)):
    """
    Son 10 URL'i HTML olarak döndürür.
    HTMX sayfa yüklenince bu endpoint'i çağırır.
    """
    kayitlar = (
        db.query(KisaURL)
        .order_by(KisaURL.olusturulma_zamani.desc())
        .limit(10)
        .all()
    )

    # Her kayıt için kisa_url'yi ekle
    kayit_listesi = [
        {
            "orijinal_url": k.orijinal_url,
            "kisa_url": f"{settings.base_url}/{k.kod}",
            "tiklama_sayisi": k.tiklama_sayisi,
        }
        for k in kayitlar
    ]

    if not kayit_listesi:
        return HTMLResponse(
            '<p class="text-gray-400 text-sm text-center py-4">'
            'Henüz kısaltma yok. İlk URL\'yi ekle!</p>'
        )

    # Her satır için template'i render et ve birleştir
    html_parcalari = []
    for kayit_dict in kayit_listesi:
        kayit_obj = type("obj", (object,), kayit_dict)()
        html = templates.get_template("partials/url_satiri.html").render(
            kayit=kayit_obj
        )
        html_parcalari.append(html)

    return HTMLResponse("\n".join(html_parcalari))
```

---

## HTMX Mantığını Anlamak — Adım Adım

Kullanıcı URL kısaltınca ne oluyor:

```
1. Kullanıcı URL yazıp "Kısalt" butonuna tıklıyor

2. HTMX formu görüyor:
   hx-post="/ui/kisalt" → POST /ui/kisalt'a istek at
   hx-target="#sonuc"  → sonucu #sonuc elementine koy
   Form verisi otomatik gönderiliyor

3. FastAPI /ui/kisalt fonksiyonu çalışıyor
   Form'dan url değeri alınıyor
   Veritabanına kaydediliyor
   partials/url_satiri.html render ediliyor → HTML string döndürüyor

4. HTMX dönen HTML'i alıyor
   #sonuc div'inin innerHTML'ini bu HTML ile değiştiriyor

5. Sayfa yenilenmedi. Kullanıcı formu tekrar kullanabilir.
```

Bu akışı anlamak Next.js, React vs. öğrenmeden modern web deneyimi yazmana yeter.

---

## Çalıştırma

```bash
docker compose up --build
```

Tarayıcıda aç: http://localhost:8000

---

## Tailwind Sınıflarını Okumak

İlerleyen derslerde kendi tasarımlarını yaparken bu mantıkla sınıfları kendin türetebilirsin:

```
Boyut:    text-sm / text-base / text-lg / text-xl / text-2xl
Renk:     text-gray-400 / text-gray-600 / text-gray-800
          bg-white / bg-gray-50 / bg-blue-600
          border-gray-200 / border-blue-500
Boşluk:   p-4 (tüm yönler) / px-6 (yatay) / py-3 (dikey)
          m-4 / mx-auto / mt-4 / mb-6
Köşe:     rounded / rounded-lg / rounded-xl / rounded-2xl / rounded-full
Gölge:    shadow-sm / shadow / shadow-md / shadow-lg
Flex:     flex / items-center / justify-between / gap-3
Genişlik: w-full / max-w-3xl / flex-1 / shrink-0
Hover:    hover:bg-blue-700 / hover:text-blue-600 / hover:underline
Geçiş:    transition-colors / transition-all
```

---

## Neyi İyi Yaptık, Neyi Neden?

1. **API route'larına dokunmadık.** `/kisalt` endpoint'i hala JSON döndürüyor. Hem API hem web arayüzü aynı anda çalışıyor. Bir mobil uygulama yazmak istesen API'yi olduğu gibi kullanırsın.

2. **`/ui/` prefix'i kullandık.** UI route'larını API route'larından ayırdık. İleride API versiyonlama yapınca (`/v2/kisalt`) karışıklık olmaz.

3. **Template fragment (parça) kullandık.** `url_satiri.html` hem liste hem de kısaltma sonrası için kullanılıyor. Tek bir şablonu iki yerde kullanmak = DRY (Don't Repeat Yourself).

4. **HTMX indicator kullandık.** `hx-indicator="#yukleniyor"` ile yükleniyor göstergesi ekledik. Kullanıcı "buton çalıştı mı?" diye merak etmiyor.

---

## İsteğe Bağlı Geliştirmeler

- [ ] Kopyala butonu tıklanınca "Kopyalandı!" yazısı çıksın (HTMX ile yapılabilir)
- [ ] Liste her kısaltma sonrası otomatik güncellensin:
  `hx-trigger="urlKisaltildi from:body"` ile özel event kullan
- [ ] Boş liste için güzel bir "empty state" tasarla
- [ ] Hata mesajı 3 saniye sonra otomatik kaybolsun (HTMX `hx-swap="outerHTML swap:3s"`)

---

## Özet

Bu derste şunları yaptın:

- Tailwind CSS'in utility-first mantığını kavradı
- HTMX ile sayfa yenilemeden form gönderimi yaptı
- Jinja2 template inheritance öğrendi (base.html → index.html)
- Template fragment (parça şablon) kavramını uyguladı
- API ve UI route'larını birbirinden ayırdı

---

## Bir Sonraki Ders

**Ders 3: Kullanıcı Oturumları ve JWT**

Bu URL kısaltıcıya login sistemi ekleyeceğiz. Her kullanıcı kendi URL'lerini görsün. JWT token ile stateless kimlik doğrulama, şifre hash'leme, korumalı route'lar.

---

*Tailwind sınıfları ezberlemene gerek yok — tailwindcss.com/docs adresini açık tut ve arama kutusuna ne istediğini yaz. Birkaç haftada göreceksin ki en çok kullandıkların aklında kalacak.*
