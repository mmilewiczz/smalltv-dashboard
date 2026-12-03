# SmallTV Dashboard

[English](#english) · [简体中文](#简体中文) · Polski

![Wersja](https://img.shields.io/github/v/release/mmilewiczz/smalltv-dashboard?label=wersja) ![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-green)

Aplikacja dla Windows, która zamienia mały ekran **GeekMagic SmallTV Pro** w tablicę informacyjną na biurku. Działa w tle z ikoną przy zegarze i przełącza ekrany co kilkanaście sekund.

| Ekran | Co pokazuje | Co trzeba ustawić |
|---|---|---|
| **Claude** | Zużycie limitów subskrypcji: sesja 5 h i tydzień, czas do resetu | Zalogowany Claude Code |
| **Pogoda** | Temperatura, opis, opady w ciągu 12 h, prognoza na 3 dni | Miejscowość |
| **BIG DATE** | Dzień miesiąca na dużych klapkach jak w zegarze HTC, miesiąc i rok | Nic |
| **Komputer** | Obciążenie i temperatury CPU/GPU, RAM, VRAM | Nic (temperatura CPU: jeden przycisk) |
| **Obrazki i GIF-y** | Twoje zdjęcia i animowane GIF-y (pliki, foldery, linki z Giphy) | Wybór plików |
| **Teraz gra** | Okładka, tytuł i wykonawca z dowolnego odtwarzacza | Nic |
| **Newsy** | Karuzela najnowszych nagłówków z RSS | Nic (domyślnie Polsat News) |
| **Steam** | Ostatnio grana gra z okładką, godziny | Klucz Steam API |
| **Kalendarz** | Najbliższe wydarzenia z odliczaniem | Link iCal z Google/Outlooka |
| **Odliczanie** | Ile dni do ważnej daty | Daty |
| **Powietrze** | Jakość powietrza, PM2.5/PM10, prognoza | Miejscowość |
| **GitHub** | Commity, wykres 14 dni, status buildów | Nazwa repozytorium |
| **Powiadomienia Claude Code** | Plansza „Gotowe!” / „Czeka na Ciebie” poza kolejką | Jedno kliknięcie w ustawieniach |

Ekrany bez potrzebnych ustawień są po prostu pomijane. „Teraz gra” pojawia się tylko wtedy, gdy coś gra.

## Instalacja

1. Wejdź w zakładkę **[Releases](../../releases)** i pobierz najnowszy plik **`SmallTV-Dashboard-Setup-….exe`**.
2. Uruchom go. Jeśli Windows pokaże okno „System Windows ochronił ten komputer”, kliknij **Więcej informacji → Uruchom mimo to**. Aplikacja nie ma płatnego certyfikatu podpisu, stąd to ostrzeżenie.
3. Instalator nie potrzebuje uprawnień administratora. Domyślnie zaznaczone jest „Uruchamiaj automatycznie przy starcie Windows”.
4. Po instalacji otworzy się okno ustawień. W zakładce **Ogólne** kliknij **Znajdź automatycznie**, potem **Wyślij ekran testowy**, a na koniec **Zapisz i zamknij**.

Gotowe. Aplikacja działa w tle; jej ikona jest przy zegarze (może być schowana pod strzałką **^**).

> **Wersja przenośna:** plik `SmallTV-Dashboard-portable-….zip` z Releases. Rozpakuj i uruchom `SmallTVDashboard.exe`. Autostart włączysz w ustawieniach.

### Wymagania

- Windows 10 lub 11.
- SmallTV Pro podłączony do **tego samego Wi‑Fi** co komputer. Sieć `GIFTV`, którą ekran tworzy przy pierwszej konfiguracji, potem znika. Tak ma być.
- Ekran w trybie **albumu zdjęć** (aplikacja przełącza go sama; jeśli nie, wybierz album przyciskiem na obudowie).

## Obsługa

**Ikona przy zegarze** (prawy przycisk myszy):

- **Ustawienia…** (albo dwuklik na ikonie)
- **Pokaż teraz** – wybrany ekran przez minutę
- **Wstrzymaj wyświetlanie**
- **Uruchamiaj z Windows**
- **Otwórz folder z logami**
- **Zakończ**

Kolor kropki na ikonie: 🟢 działa, 🟠 ostrzeżenie (np. nic do pokazania), 🔴 nie widzi ekranu, ⚪ wstrzymane. Po najechaniu myszą widać szczegóły.

**Język i wygląd:** w zakładce **Ogólne** wybierzesz język (🇵🇱 polski, 🇬🇧 angielski, 🇨🇳 chiński uproszczony) i motyw okna (systemowy, jasny albo ciemny). Zmiana działa od razu, także na ekranie SmallTV i w menu ikony. Przy pierwszym uruchomieniu język dobiera się sam według ustawień Windows.

**Okno ustawień:** każdy ekran ma swoją zakładkę z opisem, polami, instrukcją „Jak to ustawić” z przyciskami do potrzebnych stron, a z prawej **podgląd** i przycisk **Pokaż teraz na SmallTV**. Kolejność ekranów i ich włączanie ustawisz w zakładce **Ogólne**. Zakładka **O programie** pokazuje wersję, autora, licencję i linki do projektu.

## Konfiguracja poszczególnych ekranów

### Claude
Potrzebny jest **Claude Code zalogowany kontem claude.ai** (Pro lub Max). W PowerShell:

```powershell
irm https://claude.ai/install.ps1 | iex
```

Jeśli po instalacji `claude` nie jest rozpoznawane, dodaj folder do PATH:

```powershell
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path","User") + ";$env:USERPROFILE\.local\bin", "User")
$env:Path += ";$env:USERPROFILE\.local\bin"
```

Potem uruchom `claude`, zaloguj się kontem claude.ai i wpisz `/exit`. Claude Code nie musi być włączony. Aplikacja korzysta tylko z zapisanego logowania i w razie potrzeby sama je odświeża (da się to wyłączyć w ustawieniach). Nie używaj `claude setup-token`, bo taki token nie ma uprawnienia do odczytu limitów.

### Komputer
Nic nie trzeba instalować. Obciążenie CPU, RAM i dysk działają od razu, a **temperaturę, obciążenie i pamięć karty graficznej** (NVIDIA, AMD, Intel) aplikacja czyta z Windows tak jak Menedżer zadań (Windows 10 2004 lub nowszy, aktualny sterownik).

**Temperatura procesora:** Windows podaje ją zwykłym programom tylko na części laptopów. Na pozostałych komputerach (np. stacjonarne z AMD Ryzen) w zakładce **Komputer** kliknij **Włącz temperaturę CPU**. Windows raz zapyta o zgodę administratora, a aplikacja zainstaluje podpisany sterownik czujników [PawnIO](https://github.com/namazso/PawnIO) (ten sam, którego używa LibreHardwareMonitor) i małego pomocnika. Pomocnik startuje razem z Windows i podaje temperaturę tylko lokalnie (`127.0.0.1:47813`). Działa z kopii w *Program Files*, której zwykłe programy nie mogą podmienić. **Wyłącz** albo odinstalowanie aplikacji usuwa pomocnika i sterownik (sterownik tylko wtedy, gdy zainstalowała go ta aplikacja).

### Obrazki i GIF-y
W zakładce kliknij **Dodaj pliki…** albo **Dodaj folder…** (można też wkleić link do GIF-a, np. ze strony Giphy). Przy każdej kolejce tego ekranu pokazuje się następny obrazek. Aplikacja sama przycina wszystko do 240×240, a GIF-y zmniejsza (mniej kolorów i klatek) tak, żeby zmieściły się w pamięci ekranu. **GIF-y odtwarza sam SmallTV** - każdy jest wysyłany tylko raz, potem tylko przełączany, więc nie obciąża komputera ani Wi-Fi. Ekran ma ok. 1 MB pamięci, z czego na GIF-y zostaje ok. 600 KB: najlepiej sprawdzają się 2-4 krótkie GIF-y. Zdjęć może być dowolnie dużo.

W zakładce **Powiadomienia Claude Code** możesz też wybrać GIF, który pokaże się zamiast planszy „Gotowe!”.

Strumieniowanie obrazu na żywo (np. z gry) nie jest możliwe na fabrycznym firmwarze - ekran nie ma takiego trybu, a wysyłka jednej klatki trwa ok. sekundy.

### Pogoda
Wpisz miejscowość (jeśli była wpisana przy „Powietrzu”, pogoda przejmie ją sama). Dane z Open-Meteo, bez klucza.

### Newsy
Domyślnie Polsat News. W zakładce możesz dodać gotowe źródła z listy albo wkleić adres RSS dowolnego serwisu (format `Nazwa | adres`).

### Steam
Klucz API zdobędziesz na <https://steamcommunity.com/dev/apikey> (jako domenę wpisz np. `localhost`). Wklej klucz i link do swojego profilu. W Steamie ustaw *Edytuj profil → Prywatność → Szczegóły gier: Publiczne*.

### Kalendarz
Google Calendar: *Ustawienia → wybierz kalendarz → Integracja kalendarza → Tajny adres w formacie iCal*. Outlook: *Ustawienia → Kalendarz → Kalendarze udostępnione → Opublikuj*. Link działa jak hasło – nie udostępniaj go nikomu.

### Powiadomienia Claude Code
Zakładka **Powiadomienia Claude Code → Zainstaluj w Claude Code**. Aplikacja dopisze dwa krótkie hooki do `%USERPROFILE%\.claude\settings.json`; pozostałe ustawienia zostają nietknięte, a przy pierwszej zmianie powstaje kopia zapasowa. Otwarte sesje Claude Code uruchom ponownie.

## Zużycie zasobów

Jeden proces, który przez większość czasu śpi. Dane są pobierane tylko tuż przed pokazaniem danego ekranu, a obrazek jest wysyłany na SmallTV tylko wtedy, gdy się zmienił. Ekrany niezmienione są tylko przełączane, bez zapisywania pamięci urządzenia.

## Prywatność

- Ustawienia, log i pamięć podręczna są w `%APPDATA%\SmallTV Dashboard`. Plik `config.json` zawiera Twoje klucze – nie udostępniaj go.
- Token Claude trafia wyłącznie do serwerów Anthropic, klucz Steam wyłącznie do Steama, token GitHub wyłącznie do GitHuba. Dane o komputerze i muzyce nie opuszczają komputera. Na SmallTV trafiają tylko gotowe obrazki.
- Lokalny serwer powiadomień nasłuchuje wyłącznie na `127.0.0.1` (niedostępny z sieci).

## Rozwiązywanie problemów

| Problem | Co zrobić |
|---|---|
| Czerwona kropka, „Nie znaleziono ekranu” | Sprawdź, czy ekran i komputer są w tym samym Wi‑Fi (nie w sieci dla gości), wyłącz VPN, kliknij „Znajdź automatycznie”. Adres znajdziesz też w panelu routera. |
| Ekran pokazuje zegar zamiast obrazków | Przełącz SmallTV na album zdjęć przyciskiem na obudowie. W panelu www ekranu wyłącz autoodtwarzanie albumu. |
| Claude: „Brak logowania” / „Sesja wygasła” | Uruchom `claude` i zaloguj się ponownie. |
| Steam: „Profil prywatny” | Ustaw „Szczegóły gier: Publiczne”. |
| Brak temperatury CPU („— °C”) | W zakładce **Komputer** kliknij **Włącz temperaturę CPU** i potwierdź okno Windows. |
| GIF się nie pokazuje | Ekran ma ok. 1 MB na pliki. Stan w ustawieniach pokaże „Za mało miejsca…”; usuń zbędne GIF-y albo zmniejsz „Największy GIF”. Sprawdź też, czy plik nadal jest w tym samym miejscu na dysku. |
| Coś innego | Ikona przy zegarze → *Otwórz folder z logami* → plik `app.log`. |

## Ograniczenia

- Ekran odświeża się tylko wtedy, gdy komputer jest włączony.
- Fabryczny firmware SmallTV wyświetla tylko obrazki zapisane w pamięci urządzenia, więc dane nie są w czasie rzeczywistym (odświeżenie przy każdym pokazaniu ekranu).
- Dane o limitach Claude pochodzą z nieudokumentowanego endpointu, z którego korzysta `/usage` w Claude Code. Anthropic może go zmienić.
- Komunikacja z SmallTV opiera się na nieoficjalnie opisanym HTTP API fabrycznego firmware'u.

---

## Dla programistów

```bash
pip install -r requirements.txt
python run.py                  # aplikacja
python run.py --demo podglady  # wszystkie ekrany jako PNG
python run.py --selftest       # autotest
python tests/test_app.py       # testy (bez sprzętu i internetu - serwisy są udawane)
```

Struktura:

- `smalltv/core.py` – rysowanie 240×240, klient SmallTV, wyszukiwanie w sieci, klasa bazowa `Screen`
- `smalltv/screens/*.py` – ekrany; nowy ekran to klasa z `update()`, `render()`, `FIELDS` (pola w ustawieniach) dopisana do `screens/__init__.py`
- `smalltv/engine.py` – wątek rotacji i wysyłki
- `smalltv/ui.py` (tkinter), `tray.py` (pystray), `server.py` (hooki, jedna kopia), `autostart.py`
- `packaging/` – instalator Inno Setup i skrypt CI; `.github/workflows/build.yml` buduje `.exe` i instalator na Windows, a po tagu `v*` publikuje wydanie

Tłumaczenia: teksty w kodzie są po polsku i przechodzą przez `_("…")` z `smalltv/i18n.py`; angielski i chiński są w `smalltv/i18n_data.py`. `python tools/i18n_keys.py` wypisuje wszystkie teksty, a test pilnuje, żeby każdy miał tłumaczenie. Nowy język to nowa kolumna w `i18n_data.py`, wpis w `LANGUAGES` i flaga w `theme.py`.

## Autor i licencja

Autor: **[mmilewiczz](https://github.com/mmilewiczz)**. Projekt jest otwarty, na licencji **[MIT](LICENSE)**: możesz go używać, zmieniać i rozpowszechniać, także komercyjnie, zachowując informację o autorze. Licencje użytych bibliotek i fontu: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Dane o powietrzu: [Open-Meteo](https://open-meteo.com) (CC BY 4.0).

Zgłoszenia błędów i pomysły: [Issues](https://github.com/mmilewiczz/smalltv-dashboard/issues).

---

## English

A Windows app that turns the **GeekMagic SmallTV Pro** desk display into an info board: Claude subscription limits, weather, PC load and temperatures (no extra software needed), now playing, news, Steam, calendar, countdown, air quality and GitHub, plus instant Claude Code alerts. It runs in the background with a tray icon and uses very little CPU and memory.

1. Download **`SmallTV-Dashboard-Setup-….exe`** from [Releases](../../releases) and run it. If Windows SmartScreen warns you, click **More info → Run anyway** (the app isn't code-signed).
2. In the settings window click **Find automatically**, then **Send test screen** and **Save and close**.
3. Pick the language (English, Polish, Simplified Chinese) and the window theme (system, light, dark) in the **General** tab.

The screen must be on the same Wi-Fi as the PC and in photo album mode. License: MIT, author [mmilewiczz](https://github.com/mmilewiczz).

## 简体中文

一款 Windows 应用，把 **GeekMagic SmallTV Pro** 桌面小屏幕变成信息看板：Claude 订阅限额、电脑负载与温度、正在播放、新闻、Steam、日历、倒计时、空气质量和 GitHub，并可即时显示 Claude Code 通知。它在后台运行，托盘中有图标，占用的 CPU 和内存极少。

1. 从 [Releases](../../releases) 下载 **`SmallTV-Dashboard-Setup-….exe`** 并运行。如果 Windows SmartScreen 发出警告，请点击 **更多信息 → 仍要运行**（应用没有代码签名）。
2. 在设置窗口中点击 **自动查找**，然后点击 **发送测试画面**，最后点击 **保存并关闭**。
3. 在 **常规** 标签页中选择语言（简体中文、English、Polski）和窗口外观（跟随系统、浅色、深色）。

屏幕必须与电脑连接同一个 Wi-Fi，并处于相册模式。许可证：MIT，作者 [mmilewiczz](https://github.com/mmilewiczz)。
