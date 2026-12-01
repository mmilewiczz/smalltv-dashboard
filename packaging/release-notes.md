## Co nowego w 1.2.0

- **Pogoda**: temperatura, opis, opady w najbliższych 12 godzinach i prognoza na 3 dni (Open-Meteo, bez klucza). Miejscowość wpisana przy „Powietrzu” przechodzi sama.
- **Temperatury bez dodatkowych programów**: temperaturę, obciążenie i pamięć karty graficznej (NVIDIA, AMD, Intel) aplikacja czyta z Windows jak Menedżer zadań; temperaturę procesora ze strefy termicznej Windows (działa na większości laptopów; stałe atrapy z płyt głównych są odrzucane). LibreHardwareMonitor nie jest już potrzebny - zostaje tylko jako opcja.

## Wcześniej (1.1)

- Języki: polski, angielski, chiński uproszczony; ciemny motyw; zakładka „O programie”; licencja MIT.

## Jak zainstalować

1. Pobierz **SmallTV-Dashboard-Setup-….exe** (niżej, w sekcji *Assets*) i uruchom. Twoje ustawienia zostają.
2. Jeśli Windows pokaże „System Windows ochronił ten komputer”, kliknij **Więcej informacji → Uruchom mimo to** (aplikacja nie ma płatnego podpisu cyfrowego).
3. Po instalacji otworzy się okno ustawień: kliknij **Znajdź automatycznie**, potem **Zapisz i zamknij**.

Aplikacja działa w tle - jej ikona jest przy zegarze. Szczegóły w pliku README repozytorium.

Wersja przenośna (bez instalacji): **SmallTV-Dashboard-portable-….zip** - rozpakuj i uruchom `SmallTVDashboard.exe`.

---

**English:** v1.2.0 adds a weather screen (now, rain in the next 12 h, 3-day forecast) and reads GPU temperature/load/VRAM and the Windows thermal zone directly, so LibreHardwareMonitor is no longer needed.

**简体中文：** v1.2.0 新增天气页面（当前天气、12 小时降水、3 天预报），并直接从 Windows 读取显卡温度/负载/显存和热区温度，不再需要 LibreHardwareMonitor。
