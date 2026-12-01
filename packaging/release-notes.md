## Co nowego w 1.3

- **Obrazki i GIF-y**: nowy ekran z Twoimi zdjęciami i animowanymi GIF-ami - z dysku, z całego folderu albo z linku (np. Giphy). Aplikacja sama przycina je do 240×240 i zmniejsza GIF-y tak, żeby zmieściły się w pamięci ekranu. GIF-y odtwarza sam SmallTV, wysyłane są tylko raz.
- **Własny GIF zamiast planszy „Gotowe!”** po zakończeniu zadania przez Claude Code (i osobny, gdy Claude czeka na Ciebie).

## Wcześniej (1.2)

- **Pogoda**: temperatura, opis, opady w najbliższych 12 godzinach i prognoza na 3 dni (Open-Meteo, bez klucza). Miejscowość wpisana przy „Powietrzu” przechodzi sama.
- **Temperatury bez dodatkowych programów**: temperaturę, obciążenie i pamięć karty graficznej (NVIDIA, AMD, Intel) aplikacja czyta z Windows jak Menedżer zadań; temperaturę procesora ze strefy termicznej Windows (działa na większości laptopów; stałe atrapy z płyt głównych są odrzucane). LibreHardwareMonitor nie jest już potrzebny - zostaje tylko jako opcja.

### 1.1

- Języki: polski, angielski, chiński uproszczony; ciemny motyw; zakładka „O programie”; licencja MIT.

## Jak zainstalować

1. Pobierz **SmallTV-Dashboard-Setup-….exe** (niżej, w sekcji *Assets*) i uruchom. Twoje ustawienia zostają.
2. Jeśli Windows pokaże „System Windows ochronił ten komputer”, kliknij **Więcej informacji → Uruchom mimo to** (aplikacja nie ma płatnego podpisu cyfrowego).
3. Po instalacji otworzy się okno ustawień: kliknij **Znajdź automatycznie**, potem **Zapisz i zamknij**.

Aplikacja działa w tle - jej ikona jest przy zegarze. Szczegóły w pliku README repozytorium.

Wersja przenośna (bez instalacji): **SmallTV-Dashboard-portable-….zip** - rozpakuj i uruchom `SmallTVDashboard.exe`.

---

**English:** v1.3 adds a Pictures & GIFs screen (your photos and animated GIFs, played by the SmallTV itself) and optional custom GIFs for Claude Code alerts. v1.2 added a weather screen (now, rain in the next 12 h, 3-day forecast) and reads GPU temperature/load/VRAM and the Windows thermal zone directly, so LibreHardwareMonitor is no longer needed.

**简体中文：** v1.3 新增“图片和 GIF”页面（你的照片和动图，由 SmallTV 自行播放），并可为 Claude Code 通知设置自定义 GIF。v1.2 新增天气页面（当前天气、12 小时降水、3 天预报），并直接从 Windows 读取显卡温度/负载/显存和热区温度，不再需要 LibreHardwareMonitor。
