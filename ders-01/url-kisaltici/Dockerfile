# Python 3.12'nin slim versiyonunu base image olarak kullan.
# "slim" = gereksiz sistem araçları olmayan, küçük imaj (~150MB).
# Alpine kullanma — binary uyumsuzluk sorunları çıkarır.
FROM python:3.12-slim

# Container içinde çalışma dizinini ayarla.
# Bundan sonraki tüm komutlar bu klasörde çalışır.
WORKDIR /app

# ÖNCE sadece requirements.txt kopyala.
# Neden? Docker her satırı cache'ler. Kod değişince
# requirements değişmediği sürece pip install tekrar çalışmaz.
# Bu build süresini çok kısaltır.
COPY requirements.txt .

# Bağımlılıkları yükle.
# --no-cache-dir = gereksiz cache dosyaları oluşturma, imaj küçük kalsın
RUN pip install --no-cache-dir -r requirements.txt

# Şimdi uygulama kodunu kopyala.
# Bu katman en sık değişir, bu yüzden en sona bıraktık.
COPY . .

# Container dışarıya 8000 portunu açar.
# Bu bilgilendirme amaçlı — asıl port açma docker-compose'da olur.
EXPOSE 8000

# Container başladığında çalışacak komut.
# --host 0.0.0.0 = container dışından erişime izin ver
# --reload = kod değişince otomatik yeniden başla (geliştirme için)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]