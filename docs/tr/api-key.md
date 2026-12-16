# API anahtarı

`inflation`, `unemployment` ve `DF_` tabloları TÜİK'in resmî SDMX web servisinden gelir; bu servis ücretsiz, kişisel bir API anahtarı ister. Diğer bütün veri setleri anahtarsız çalışır.

1. [veriportali.tuik.gov.tr](https://veriportali.tuik.gov.tr) adresinde hesap açın ve giriş yapın.
2. "Kullanıcı Bilgileri" sayfasında telefonunuzu SMS ile doğrulayın ve API anahtarı üretin. Türk telefon numaranız yoksa erişim için info@tuik.gov.tr adresine yazın.
3. Anahtarı `TUIK_API_KEY` ortam değişkenine koyun ve Python'u yeniden başlatın:

```powershell
# Windows (PowerShell)
[Environment]::SetEnvironmentVariable("TUIK_API_KEY", "<anahtarınız>", "User")
```

```bash
# macOS / Linux (satırı ~/.bashrc ya da ~/.zshrc dosyasına ekleyin)
export TUIK_API_KEY="<anahtarınız>"
```

```python
# Colab / Jupyter, yalnızca bu oturum için
import os

os.environ["TUIK_API_KEY"] = "<anahtarınız>"
```

Anahtarınızı paylaştığınız kodlara ya da notebook'lara asla yapıştırmayın. Anahtar yoksa fonksiyonlar bu adımları anlatan bir `tuik.TuikAuthError` verir. Anahtar yalnızca veri indirmek gerektiğinde okunur: son 7 günde indirilen tablo önbellekten gelir. Anahtar çalışmayı bırakırsa önbellekteki eski kopya bir uyarıyla döndürülür. Servis yavaştır ve istekler arasında beklenmesini ister; bu yüzden ilk indirme bir dakikayı bulabilir.
