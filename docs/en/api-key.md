# API key

`inflation`, `unemployment` and the `DF_` tables come from TÜİK's official SDMX web service, which needs a free personal API key. Every other dataset works without one.

1. Create an account at [veriportali.tuik.gov.tr](https://veriportali.tuik.gov.tr) and sign in.
2. On the "Kullanıcı Bilgileri" (user details) page, verify your phone by SMS and generate an API key. Without a Turkish phone number, write to info@tuik.gov.tr to request access.
3. Put the key in the `TUIK_API_KEY` environment variable, then restart Python:

```powershell
# Windows (PowerShell)
[Environment]::SetEnvironmentVariable("TUIK_API_KEY", "<your key>", "User")
```

```bash
# macOS / Linux (add the line to ~/.bashrc or ~/.zshrc)
export TUIK_API_KEY="<your key>"
```

```python
# Colab / Jupyter, for this session only
import os

os.environ["TUIK_API_KEY"] = "<your key>"
```

Never paste your key into code or notebooks you share. Without a key, the functions raise `tuik.TuikAuthError` with these steps. The key is read only when data must be downloaded: a table downloaded in the last 7 days comes from the cache, and if the key stops working an older cached copy is returned with a warning. The service is slow and asks clients to wait between requests, so a first download can take up to a minute.
