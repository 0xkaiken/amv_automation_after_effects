# 🎬 Anime Clip Analyzer - LOCAL VERSION

**API Key gerektirmeyen, tamamen ücretsiz, kendi bilgisayarında çalışan versiyon!**

## 🆚 Kimi vs Local Versiyon

| Özellik | Kimi Versiyon | Local Versiyon |
|---------|---------------|----------------|
| API Key | Gerekli (Kimi) | ❌ Gereksiz |
| Ücretli | Evet (kullanıma göre) | 🆓 Tamamen ücretsiz |
| İnternet | Gerekli | Sadece kurulumda |
| Gizlilik | Videolar Kimi'ye gider | 🏠 Videolar kendi PC'de kalır |
| Hız | Hızlı | İlk sefer yavaş, sonrası iyi |
| Kalite | Çok iyi | İyi (bazen daha yaratıcı 😄) |

## 🚀 Kurulum

### Adım 1: Ollama'yı İndir

https://ollama.com/download

Windows için indir, kurulum sihirbazını çalıştır.

### Adım 2: Modeli İndir

**Komut Satırı** (CMD) veya **PowerShell** aç:

```bash
ollama pull llava
```

Bu ~4.5 GB indirecek ve kuracak. İlk sefer uzun sürer.

### Adım 3: Python Paketleri

```bash
pip install opencv-python requests
```

## 🎮 Kullanım

### GUI ile (Kolay)

```bash
# Çift tıkla:
Run_Local_Analyzer.bat

# Veya:
python anime_clip_analyzer_local.py
```

### CLI ile

```bash
python anime_clip_analyzer_local.py "C:\path\to\your\clips"
```

## ⚙️ Ayarlar

### Model Seçimi

GUI'den veya CLI'dan:
- `llava` (varsayılan) - Genel amaçlı, iyi performans
- `llava-phi3` - Daha hızlı, daha küçük
- `bakllava` - Alternatif versiyon

### Frame Sayısı

Local model için **1 frame önerilir**:
- Daha hızlı analiz (10-30 sn)
- Daha az RAM/CPU kullanımı
- Yeterli doğruluk

## 💡 İpuçları

1. **İlk analiz yavaştır** - Model belleğe yükleniyor
2. **Sonraki analizler hızlanır** - Model cache'de kalır
3. **RAM kullanımı** - 4-8 GB RAM önerilir
4. **GPU** - Varsa ekran kartı kullanır, yoksa CPU ile çalışır

## 🔧 Sorun Giderme

### "Ollama çalışmıyor"

Ollama servisini başlat:
```bash
# Windows arama → "Ollama" yaz → uygulamayı aç
# Veya PowerShell'de:
ollama serve
```

### "Model not found"

```bash
ollama pull llava
```

### Çok yavaş

- Frame sayısını 1'e düşür
- Daha küçük model dene: `llava-phi3`
- Diğer uygulamaları kapat

## 📊 Karşılaştırma

### Kimi API
```
💰 Maliyet: ~0.05 RMB/video
⚡ Hız: ~2-3 saniye/video
🎯 Doğruluk: Çok yüksek
```

### Local LLaVA
```
💰 Maliyet: 0 (ücretsiz!)
⚡ Hız: ~15-30 saniye/video (ilk), sonra ~5-10 sn
🎯 Doğruluk: Yüksek, bazen daha yaratıcı sonuçlar
```

## 🎯 Hangisini Kullanmalı?

| Senaryo | Öneri |
|---------|-------|
| Hızlı, toplu işlem | Kimi API |
| Ücretsiz, gizli | Local LLaVA |
| Çok video (1000+) | Local LLaVA |
| En yüksek doğruluk | Kimi API |
| Test/oyun | Local LLaVA |

---

**Hazır!** `Run_Local_Analyzer.bat` dosyasına çift tıkla ve başla! 🚀
