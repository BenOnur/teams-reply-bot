# Teams Reply Bot

Microsoft Teams Web (`teams.microsoft.com`) üzerinde **kendi hesabınızla** açık kalan, ekip kanallarına veya sohbetlere gelen mesajlarda belirlediğiniz anahtar kelimeleri yakalayıp mesajı **alıntılayarak (Reply)** otomatik yanıt (`kt` vb.) gönderen Python + Playwright botu.

## Özellikler
- Kendi Teams hesabınızla çalışır (kurumsal Azure Bot / IT admin onayı gerektirmez).
- Oturumu `./browser_profile` klasöründe saklar; ilk girişten sonra tekrar şifre istemez.
- `config.json` üzerinden anahtar kelimeler, yanıt metni ve kontrol sıklığı kolayca düzenlenir.
- Yanıtlanan mesajları `replied_messages.json` dosyasında tutar, aynı mesaja iki kez yanıt vermez.

## Kurulum

```bash
pip install -r requirements.txt
playwright install chromium
```

## Yapılandırma (`config.json`)

```json
{
  "teams_url": "https://teams.microsoft.com",
  "keywords": ["kt", "kontrol", "acil"],
  "reply_text": "kt",
  "reply_delay_ms": 1000,
  "check_interval_seconds": 5,
  "case_sensitive": false,
  "headless": false
}
```

## Çalıştırma

```bash
python bot.py
```

1. Açılan tarayıcıda Teams hesabınızla giriş yapın.
2. Dinlemek istediğiniz ekip kanalını veya sohbeti açın.
3. Bot, belirlediğiniz kelimeleri içeren yeni mesajları gördüğünde otomatik olarak alıntılayıp `reply_text` değerini gönderir.

### Masaüstü Uygulamasına Doğrudan Bağlanma (Opsiyonel)
Teams masaüstü uygulamasını `--remote-debugging-port=9222` parametresiyle başlatıp `config.json` içinde `"cdp_url": "http://localhost:9222"` yazarsanız, bot doğrudan açık olan masaüstü uygulamasına bağlanır. (Aksi halde arka planda Teams Web üzerinden aynı hesapla çalışır; masaüstü uygulamasından kullanmaya devam edebilirsiniz.)
