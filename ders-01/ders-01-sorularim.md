# Sorularım

## 1. SQLite'ın thread kısıtlamasını

- SQLite'ın thread kısıtlamasını ne demek neden kısaltırız yada kısaltmasını istemeyiz.

## 2. models.py

- Aşağıdaki kod ne yapıyor 

```python
def __repr__(self) -> str:
    return f"<KisaURL kod={self.kod} url={self.orijinal_url[:30]}...>"
```

# 3. main.py

- DB den session alımı güvenlik için olduğunu tahmin ediyorum. Bunun süresi nedir? yada süreli mi?
- Depends() fonksiyonunu biraz daha detaylı anlat.

    - db: FastAPI get_db'yi çağırır, bize Session verir, bitince kapatır
    - Depends() = bağımlılık enjeksiyonu

