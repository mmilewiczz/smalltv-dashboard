# -*- coding: utf-8 -*-
"""Tłumaczenia: klucz = tekst polski z kodu, wartości = angielski (en) i chiński uproszczony (zh).

Brakujący wpis oznacza, że zostaje tekst polski - test tests/test_app.py pilnuje kompletności.
Placeholdery {nazwa} muszą zostać takie same we wszystkich językach.
"""

TR = {
    # ------------------------------------------------------------------ aplikacja
    "Aplikacja napotkała błąd i musi się zamknąć.\n\nSzczegóły w pliku:\n{path}": {
        "en": "The app ran into an error and has to close.\n\nDetails in the file:\n{path}",
        "zh": "应用程序遇到错误，必须关闭。\n\n详细信息见文件：\n{path}"},
    "Działam w tle - ikona jest przy zegarze.": {
        "en": "Running in the background - the icon is next to the clock.",
        "zh": "正在后台运行——图标在时钟旁边。"},

    # ------------------------------------------------------------------ core
    "Ekran": {"en": "Screen", "zh": "屏幕"},
    "{err} · dane z {t}": {"en": "{err} · data from {t}", "zh": "{err} · 数据来自 {t}"},
    "nieaktualne · dane z {t}": {"en": "outdated · data from {t}", "zh": "已过期 · 数据来自 {t}"},
    "akt. {t}": {"en": "upd. {t}", "zh": "更新于 {t}"},
    "Urządzenie zwróciło HTTP {code} przy wysyłce": {
        "en": "The device returned HTTP {code} during upload", "zh": "上传时设备返回 HTTP {code}"},
    "Urządzenie odrzuciło wybór obrazka (HTTP {code})": {
        "en": "The device rejected the image selection (HTTP {code})", "zh": "设备拒绝了图片选择（HTTP {code}）"},
    "Nie mogę połączyć się z {addr}: {err}": {"en": "Can't connect to {addr}: {err}", "zh": "无法连接到 {addr}：{err}"},
    "Wysyłka obrazka nie powiodła się: {err}": {"en": "Image upload failed: {err}", "zh": "图片上传失败：{err}"},
    "Ekran odrzucił plik {name} (za mało miejsca albo zły format)": {
        "en": "The screen rejected {name} (not enough space or wrong format)", "zh": "屏幕拒绝了文件 {name}（空间不足或格式错误）"},
    "Ekran nie zapisał pliku {name} (za mało miejsca?)": {"en": "The screen did not save {name} (not enough space?)",
                                                          "zh": "屏幕未保存文件 {name}（空间不足？）"},
    "Za mało miejsca na ekranie na GIF: wolne {free} KB, potrzeba {need} KB": {
        "en": "Not enough space on the screen for the GIF: {free} KB free, {need} KB needed",
        "zh": "屏幕空间不足以存放 GIF：可用 {free} KB，需要 {need} KB"},

    # ------------------------------------------------------------------ silnik
    "Szukam ekranu SmallTV w sieci…": {"en": "Looking for the SmallTV screen on the network…",
                                       "zh": "正在网络中查找 SmallTV 屏幕…"},
    "Nic do pokazania (np. nic nie gra)": {"en": "Nothing to show (e.g. nothing is playing)",
                                           "zh": "没有可显示的内容（例如没有在播放）"},
    "Znaleziono kilka ekranów - wybierz adres w ustawieniach": {
        "en": "Found several screens - choose the address in the settings", "zh": "找到多个屏幕——请在设置中选择地址"},
    "Nie znaleziono ekranu SmallTV w sieci": {"en": "No SmallTV screen found on the network",
                                              "zh": "网络中未找到 SmallTV 屏幕"},
    "Wyświetlam: {name}": {"en": "Showing: {name}", "zh": "正在显示：{name}"},
    "powiadomienie Claude Code": {"en": "Claude Code notification", "zh": "Claude Code 通知"},
    "Żaden ekran nie jest skonfigurowany - otwórz ustawienia": {
        "en": "No screen is set up - open the settings", "zh": "尚未配置任何页面——请打开设置"},
    "Ekran nie odpowiada ({addr})": {"en": "The screen is not responding ({addr})", "zh": "屏幕无响应（{addr}）"},
    "Wstrzymane": {"en": "Paused", "zh": "已暂停"},
    "Nie znaleziono ekranu - wpisz adres w ustawieniach": {
        "en": "Screen not found - enter its address in the settings", "zh": "未找到屏幕——请在设置中输入地址"},

    # ------------------------------------------------------------------ czas względny
    "przed chwilą": {"en": "just now", "zh": "刚刚"},
    "{n} min temu": {"en": "{n} min ago", "zh": "{n} 分钟前"},
    "{n} godz. temu": {"en": "{n} h ago", "zh": "{n} 小时前"},
    "wczoraj": {"en": "yesterday", "zh": "昨天"},
    "{n} dni temu": {"en": "{n} days ago", "zh": "{n} 天前"},
    "dziś": {"en": "today", "zh": "今天"},

    # ------------------------------------------------------------------ powietrze
    "Powietrze": {"en": "Air", "zh": "空气"},
    "Jakość powietrza i smog w Twojej miejscowości z prognozą na 12 godzin.": {
        "en": "Air quality and smog in your town with a 12-hour forecast.",
        "zh": "你所在城市的空气质量和雾霾，附 12 小时预报。"},
    "Dane pochodzą z europejskiego modelu jakości powietrza Copernicus (przez Open-Meteo),\nbez klucza i rejestracji. Indeks 0-20 bardzo dobra, 20-40 dobra, 40-60 umiarkowana, 60-80 zła,\n80-100 bardzo zła. Paski PM2.5 i PM10 pokazują stężenie względem dobowej normy (25 i 50 µg/m³).": {
        "en": "Data comes from the European Copernicus air quality model (via Open-Meteo),\nno key or sign-up needed. "
              "Index 0-20 very good, 20-40 good, 40-60 moderate, 60-80 poor,\n80-100 very poor. The PM2.5 and PM10 "
              "bars show concentration relative to the daily limit (25 and 50 µg/m³).",
        "zh": "数据来自欧洲 Copernicus 空气质量模型（通过 Open-Meteo），\n无需密钥或注册。指数 0-20 很好，20-40 良好，"
              "40-60 中等，60-80 差，\n80-100 很差。PM2.5 和 PM10 条显示相对于日均标准（25 和 50 µg/m³）的浓度。"},
    "O źródle danych": {"en": "About the data source", "zh": "关于数据来源"},
    "Wpisz miejscowość": {"en": "Enter a town", "zh": "请输入城市"},
    "POWIETRZE": {"en": "AIR", "zh": "空气"},
    "INDEKS JAKOŚCI": {"en": "QUALITY INDEX", "zh": "质量指数"},
    "Miejscowość": {"en": "Town", "zh": "城市"},
    "Np. Kraków albo Warszawa Mokotów.": {"en": "E.g. London or Berlin Mitte.", "zh": "例如：北京 或 上海浦东。"},
    "Odświeżanie (minuty)": {"en": "Refresh (minutes)", "zh": "刷新间隔（分钟）"},
    "brak danych": {"en": "no data", "zh": "无数据"},
    "Nie znaleziono miejscowości": {"en": "Town not found", "zh": "未找到该城市"},
    "Sprawdź nazwę: {city}": {"en": "Check the name: {city}", "zh": "请检查名称：{city}"},
    "Łączenie…": {"en": "Connecting…", "zh": "连接中…"},
    "w ciągu 12 h: {label} (max ok. {h}:00)": {"en": "next 12 h: {label} (peak ~{h}:00)",
                                                "zh": "12 小时内：{label}（峰值约 {h}:00）"},
    "brak danych ({err})": {"en": "no data ({err})", "zh": "无数据（{err}）"},
    "indeks {a} ({b})": {"en": "index {a} ({b})", "zh": "指数 {a}（{b}）"},
    "Błąd Open-Meteo {code}": {"en": "Open-Meteo error {code}", "zh": "Open-Meteo 错误 {code}"},
    "Spróbuję później": {"en": "Will try later", "zh": "稍后重试"},
    "Brak internetu": {"en": "No internet", "zh": "没有网络"},
    "Błąd": {"en": "Error", "zh": "错误"},
    "bardzo dobra": {"en": "very good", "zh": "很好"},
    "dobra": {"en": "good", "zh": "良好"},
    "umiarkowana": {"en": "moderate", "zh": "中等"},
    "zła": {"en": "poor", "zh": "差"},
    "bardzo zła": {"en": "very poor", "zh": "很差"},
    "skrajnie zła": {"en": "extremely poor", "zh": "极差"},

    # ------------------------------------------------------------------ powiadomienia
    "o {t}": {"en": "at {t}", "zh": "于 {t}"},
    "Gotowe!": {"en": "Done!", "zh": "完成！"},
    "Claude skończył zadanie": {"en": "Claude finished the task", "zh": "Claude 已完成任务"},
    "Czeka na Ciebie": {"en": "Waiting for you", "zh": "等待你处理"},
    "Claude potrzebuje Twojej uwagi": {"en": "Claude needs your attention", "zh": "Claude 需要你的注意"},
    "moj-projekt": {"en": "my-project", "zh": "我的项目"},

    # ------------------------------------------------------------------ kalendarz
    "Kalendarz": {"en": "Calendar", "zh": "日历"},
    "Najbliższe wydarzenia z Twojego kalendarza z odliczaniem.": {
        "en": "Upcoming events from your calendar with a countdown.", "zh": "日历中即将到来的活动及倒计时。"},
    "Google Calendar: na komputerze otwórz Ustawienia → wybierz kalendarz po lewej →\n„Integracja kalendarza” → skopiuj „Tajny adres w formacie iCal”.\nOutlook: Ustawienia → Kalendarz → Kalendarze udostępnione → Opublikuj → link ICS.\nLink działa jak hasło do kalendarza - nie udostępniaj go nikomu.": {
        "en": "Google Calendar: on a computer open Settings → pick the calendar on the left →\n\"Integrate calendar\" "
              "→ copy the \"Secret address in iCal format\".\nOutlook: Settings → Calendar → Shared calendars → Publish "
              "→ ICS link.\nThe link works like a password to your calendar - don't share it with anyone.",
        "zh": "Google 日历：在电脑上打开“设置”→ 在左侧选择日历 →\n“集成日历”→ 复制“iCal 格式的私密地址”。\n"
              "Outlook：设置 → 日历 → 共享日历 → 发布 → ICS 链接。\n该链接相当于日历的密码——请勿分享给任何人。"},
    "Ustawienia Google Calendar": {"en": "Google Calendar settings", "zh": "Google 日历设置"},
    "Wklej link iCal do kalendarza": {"en": "Paste your calendar's iCal link", "zh": "请粘贴日历的 iCal 链接"},
    "{events} w 7 dni": {"en": "{events} in 7 days", "zh": "7 天内 {events}"},
    "za {m} min": {"en": "in {m} min", "zh": "{m} 分钟后"},
    "KALENDARZ": {"en": "CALENDAR", "zh": "日历"},
    "Prywatne linki iCal (jeden na linię)": {"en": "Private iCal links (one per line)",
                                              "zh": "私密 iCal 链接（每行一个）"},
    "Link kończy się zwykle na .ics. Możesz dodać kilka kalendarzy.": {
        "en": "The link usually ends with .ics. You can add several calendars.",
        "zh": "链接通常以 .ics 结尾。可以添加多个日历。"},
    "Ile dni do przodu": {"en": "Days ahead", "zh": "显示未来几天"},
    "{n} wydarzeń, najbliższe: {when} {title}": {"en": "{n} events, next: {when} {title}",
                                                 "zh": "{n} 个活动，下一个：{when} {title}"},
    "DZIŚ": {"en": "TODAY", "zh": "今天"},
    "TERAZ · DO {t}": {"en": "NOW · UNTIL {t}", "zh": "进行中 · 至 {t}"},
    "za {h} h {m} min": {"en": "in {h} h {m} min", "zh": "{h} 小时 {m} 分钟后"},
    "JUTRO": {"en": "TOMORROW", "zh": "明天"},
    "CAŁY DZIEŃ": {"en": "ALL DAY", "zh": "全天"},
    "Wolne!": {"en": "All clear!", "zh": "没有安排！"},
    "Brak wydarzeń w najbliższych {n} dniach": {"en": "No events in the next {n} days",
                                                "zh": "未来 {n} 天没有活动"},
    "Brak połączenia z kalendarzem": {"en": "Can't reach the calendar", "zh": "无法连接日历"},
    "Sprawdź link iCal w ustawieniach": {"en": "Check the iCal link in the settings", "zh": "请检查设置中的 iCal 链接"},
    "brak wydarzeń ({err})": {"en": "no events ({err})", "zh": "无活动（{err}）"},
    "brak wydarzeń": {"en": "no events", "zh": "无活动"},
    "Seminarium dyplomowe": {"en": "Thesis seminar", "zh": "毕业论文研讨课"},
    "s. 204, budynek C": {"en": "room 204, building C", "zh": "C 楼 204 室"},
    "Konsultacje z promotorem": {"en": "Meeting with supervisor", "zh": "与导师面谈"},
    "Oddanie rozdziału 3": {"en": "Chapter 3 due", "zh": "提交第 3 章"},
    "(bez tytułu)": {"en": "(untitled)", "zh": "（无标题）"},

    # ------------------------------------------------------------------ Claude
    "SESJA 5H": {"en": "5H SESSION", "zh": "5 小时会话"},
    "TYDZIEŃ": {"en": "WEEK", "zh": "本周"},
    "Opus": {"en": "Opus", "zh": "Opus"},
    "Sonnet": {"en": "Sonnet", "zh": "Sonnet"},
    "Aplikacje": {"en": "Apps", "zh": "应用"},
    "Cowork": {"en": "Cowork", "zh": "Cowork"},
    "Dodatkowe": {"en": "Extra", "zh": "额外用量"},
    "Claude": {"en": "Claude", "zh": "Claude"},
    "Zużycie limitów subskrypcji Claude: sesja 5-godzinna i limit tygodniowy.": {
        "en": "Claude subscription usage: the 5-hour session and the weekly limit.",
        "zh": "Claude 订阅用量：5 小时会话和每周限额。"},
    "Potrzebny jest Claude Code zalogowany Twoim kontem claude.ai (Pro lub Max).\n1. Otwórz PowerShell i wpisz:  irm https://claude.ai/install.ps1 | iex\n2. Uruchom  claude  i zaloguj się kontem claude.ai (nie kluczem API), potem wpisz /exit.\nClaude Code nie musi być włączony - aplikacja korzysta tylko z zapisanego logowania.": {
        "en": "You need Claude Code signed in with your claude.ai account (Pro or Max).\n1. Open PowerShell and type:  "
              "irm https://claude.ai/install.ps1 | iex\n2. Run  claude  and sign in with your claude.ai account (not an "
              "API key), then type /exit.\nClaude Code doesn't have to be running - the app only uses the saved sign-in.",
        "zh": "需要使用 claude.ai 账号（Pro 或 Max）登录的 Claude Code。\n1. 打开 PowerShell 并输入：  "
              "irm https://claude.ai/install.ps1 | iex\n2. 运行  claude  并用 claude.ai 账号登录（不要用 API 密钥），"
              "然后输入 /exit。\nClaude Code 无需保持运行——本应用只使用已保存的登录信息。"},
    "Instrukcja instalacji Claude Code": {"en": "Claude Code installation guide", "zh": "Claude Code 安装说明"},
    "Brak logowania Claude Code na tym komputerze": {"en": "Claude Code is not signed in on this computer",
                                                     "zh": "此电脑上未登录 Claude Code"},
    "do {t}": {"en": "until {t}", "zh": "至 {t}"},
    "Odświeżanie (sekundy)": {"en": "Refresh (seconds)", "zh": "刷新间隔（秒）"},
    "Sam odświeżaj wygasłe logowanie Claude Code": {"en": "Refresh an expired Claude Code sign-in automatically",
                                                    "zh": "自动刷新已过期的 Claude Code 登录"},
    "Wyłącz, jeśli wolisz, żeby aplikacja nie zapisywała odświeżonego tokenu.": {
        "en": "Turn off if you'd rather the app didn't save the refreshed token.",
        "zh": "如果不希望应用保存刷新后的令牌，请关闭此项。"},
    "Folder logowania Claude Code (puste = domyślny)": {"en": "Claude Code sign-in folder (empty = default)",
                                                        "zh": "Claude Code 登录文件夹（留空 = 默认）"},
    "Brak logowania": {"en": "Not signed in", "zh": "未登录"},
    "Zainstaluj Claude Code i zaloguj się: claude, potem /login": {
        "en": "Install Claude Code and sign in: claude, then /login", "zh": "请安装 Claude Code 并登录：claude，然后 /login"},
    "Nie odświeżono logowania": {"en": "Sign-in not refreshed", "zh": "登录未刷新"},
    "Uruchom claude, żeby zalogować się ponownie": {"en": "Run claude to sign in again", "zh": "请运行 claude 重新登录"},
    "nieaktywna": {"en": "inactive", "zh": "未激活"},
    "sesja {v} ({r})": {"en": "session {v} ({r})", "zh": "会话 {v}（{r}）"},
    "tydzień {v} ({r})": {"en": "week {v} ({r})", "zh": "本周 {v}（{r}）"},
    "W Claude Code wpisz /login (konto claude.ai)": {"en": "In Claude Code type /login (claude.ai account)",
                                                     "zh": "在 Claude Code 中输入 /login（claude.ai 账号）"},
    "Sesja wygasła": {"en": "Session expired", "zh": "会话已过期"},
    "Uruchom Claude Code (claude), żeby odświeżyć logowanie": {
        "en": "Run Claude Code (claude) to refresh the sign-in", "zh": "请运行 Claude Code（claude）以刷新登录"},
    "Błąd API {code}": {"en": "API error {code}", "zh": "API 错误 {code}"},
    "Spróbuję ponownie za chwilę": {"en": "Will retry shortly", "zh": "稍后重试"},
    "Dziwna odpowiedź API": {"en": "Unexpected API response", "zh": "API 返回异常"},
    "plan {p}": {"en": "plan {p}", "zh": "套餐 {p}"},
    "Uruchom claude i zaloguj się (/login)": {"en": "Run claude and sign in (/login)",
                                               "zh": "请运行 claude 并登录（/login）"},
    "Brak dostępu": {"en": "No access", "zh": "无权访问"},
    "Czy konto ma plan Pro/Max?": {"en": "Does the account have a Pro/Max plan?", "zh": "账号是否为 Pro/Max 套餐？"},
    "Za często": {"en": "Too many requests", "zh": "请求过于频繁"},
    "Odczekam chwilę": {"en": "Waiting a moment", "zh": "稍等片刻"},
    "Zły typ logowania": {"en": "Wrong sign-in type", "zh": "登录类型错误"},
    "Zaloguj się przez /login, nie setup-token": {"en": "Sign in with /login, not setup-token",
                                                  "zh": "请用 /login 登录，而不是 setup-token"},
    "Uruchom claude i zaloguj się ponownie (/login)": {"en": "Run claude and sign in again (/login)",
                                                       "zh": "请运行 claude 并重新登录（/login）"},

    # ------------------------------------------------------------------ odliczanie
    "Odliczanie": {"en": "Countdown", "zh": "倒计时"},
    "Ile dni zostało do ważnych dla Ciebie dat.": {"en": "How many days are left until the dates that matter to you.",
                                                   "zh": "距离重要日期还有多少天。"},
    "Ekran pokazuje najbliższą datę, a w stopce następną. Minione daty są pomijane.": {
        "en": "The screen shows the nearest date and the next one in the footer. Past dates are skipped.",
        "zh": "屏幕显示最近的日期，底部显示下一个。已过去的日期会被跳过。"},
    "Dodaj przynajmniej jedną datę": {"en": "Add at least one date", "zh": "请至少添加一个日期"},
    "ODLICZANIE": {"en": "COUNTDOWN", "zh": "倒计时"},
    "Daty (jedna na linię: Nazwa | RRRR-MM-DD)": {"en": "Dates (one per line: Name | YYYY-MM-DD)",
                                                   "zh": "日期（每行一个：名称 | YYYY-MM-DD）"},
    "Np.  Obrona inżynierki | 2027-02-15   albo   Wyjazd | 01.07.2027": {
        "en": "E.g.  Thesis defense | 2027-02-15   or   Trip | 01.07.2027",
        "zh": "例如：  论文答辩 | 2027-02-15   或   旅行 | 01.07.2027"},
    "Wydarzenie": {"en": "Event", "zh": "活动"},
    "Brak dat": {"en": "No dates", "zh": "没有日期"},
    "Dodaj daty w ustawieniach, np. Obrona | 2027-02-15": {"en": "Add dates in the settings, e.g. Defense | 2027-02-15",
                                                           "zh": "请在设置中添加日期，例如：答辩 | 2027-02-15"},
    "DZIŚ!": {"en": "TODAY!", "zh": "今天！"},
    "{days} do": {"en": "{days} until", "zh": "还有 {days}"},
    "brak dat": {"en": "no dates", "zh": "没有日期"},
    "potem: {name} · za {days}": {"en": "next: {name} · in {days}", "zh": "之后：{name} · {days}后"},
    "Obrona pracy inżynierskiej": {"en": "Thesis defense", "zh": "毕业论文答辩"},
    "Premiera dema gry": {"en": "Game demo launch", "zh": "游戏试玩版发布"},
    "Urodziny": {"en": "Birthday", "zh": "生日"},

    # ------------------------------------------------------------------ GitHub
    "CI OK": {"en": "CI OK", "zh": "CI 通过"},
    "CI BŁĄD": {"en": "CI FAILED", "zh": "CI 失败"},
    "CI W TOKU": {"en": "CI RUNNING", "zh": "CI 运行中"},
    "GitHub": {"en": "GitHub", "zh": "GitHub"},
    "Commity dziś i w tygodniu, wykres z 14 dni, zgłoszenia i status ostatniego builda.": {
        "en": "Commits today and this week, a 14-day chart, issues and the latest build status.",
        "zh": "今日和本周的提交、14 天图表、议题以及最近一次构建状态。"},
    "Wpisz repozytorium w formie właściciel/nazwa. Publiczne repo działa bez tokenu.\nDla prywatnego repo utwórz token (przycisk niżej): Fine-grained → wybierz repo →\nPermissions: Contents: Read, Metadata: Read, Actions: Read.": {
        "en": "Enter the repository as owner/name. Public repos work without a token.\nFor a private repo create a "
              "token (button below): Fine-grained → choose the repo →\nPermissions: Contents: Read, Metadata: Read, "
              "Actions: Read.",
        "zh": "请按“所有者/名称”格式输入仓库。公开仓库无需令牌。\n私有仓库请创建令牌（下方按钮）：Fine-grained → 选择仓库 →\n"
              "Permissions：Contents: Read、Metadata: Read、Actions: Read。"},
    "Utwórz token GitHub": {"en": "Create a GitHub token", "zh": "创建 GitHub 令牌"},
    "Wpisz repozytorium": {"en": "Enter a repository", "zh": "请输入仓库"},
    "Repozytorium": {"en": "Repository", "zh": "仓库"},
    "Np. twoj-login/nazwa-repo albo link do repo.": {"en": "E.g. your-login/repo-name or a link to the repo.",
                                                     "zh": "例如：your-login/repo-name 或仓库链接。"},
    "Token GitHub (wymagany dla prywatnych repo)": {"en": "GitHub token (required for private repos)",
                                                    "zh": "GitHub 令牌（私有仓库必填）"},
    "Fine-grained token z uprawnieniami tylko do odczytu: Contents, Metadata, Actions.": {
        "en": "Fine-grained token with read-only permissions: Contents, Metadata, Actions.",
        "zh": "具有只读权限的 Fine-grained 令牌：Contents、Metadata、Actions。"},
    "7 DNI": {"en": "7 DAYS", "zh": "7 天"},
    "ZGŁOSZENIA": {"en": "ISSUES", "zh": "议题"},
    "dziś {a}, 7 dni {b}, zgłoszenia {c}, CI {d}": {"en": "today {a}, 7 days {b}, issues {c}, CI {d}",
                                                    "zh": "今天 {a}，7 天 {b}，议题 {c}，CI {d}"},
    "Dodaj AI piratów: abordaż i ucieczka łodzią": {"en": "Add pirate AI: boarding and boat escape",
                                                    "zh": "添加海盗 AI：登船与乘船逃跑"},
    "Napraw okładki Steam": {"en": "Fix Steam covers", "zh": "修复 Steam 封面"},
    "ostatni commit {ago}": {"en": "last commit {ago}", "zh": "最近提交 {ago}"},
    "Błąd GitHub {code}": {"en": "GitHub error {code}", "zh": "GitHub 错误 {code}"},
    "Spróbuję ponownie później": {"en": "Will retry later", "zh": "稍后重试"},
    "Błąd GitHub": {"en": "GitHub error", "zh": "GitHub 错误"},
    "Nie znaleziono repo": {"en": "Repository not found", "zh": "未找到仓库"},
    "Sprawdź nazwę; prywatne repo wymaga tokenu": {"en": "Check the name; private repos need a token",
                                                   "zh": "请检查名称；私有仓库需要令牌"},
    "Zły token GitHub": {"en": "Invalid GitHub token", "zh": "GitHub 令牌无效"},
    "Wygeneruj nowy token w ustawieniach GitHub": {"en": "Generate a new token in GitHub settings",
                                                   "zh": "请在 GitHub 设置中生成新令牌"},
    "GitHub: limit zapytań": {"en": "GitHub: rate limit", "zh": "GitHub：请求次数超限"},
    "Dodaj token albo wydłuż odświeżanie": {"en": "Add a token or refresh less often", "zh": "请添加令牌或延长刷新间隔"},

    # ------------------------------------------------------------------ muzyka
    "Teraz gra": {"en": "Now playing", "zh": "正在播放"},
    "Okładka, tytuł i wykonawca utworu, który właśnie leci na komputerze.": {
        "en": "Cover, title and artist of the track playing on your computer right now.",
        "zh": "电脑上正在播放的歌曲的封面、标题和艺术家。"},
    "Działa ze Spotify, YouTube w przeglądarce, Apple Music, Tidal i innymi odtwarzaczami,\nktóre pokazują się w okienku multimediów Windows (przy regulacji głośności). Nic nie trzeba ustawiać.\nGdy nic nie gra, ekran jest pomijany w rotacji.": {
        "en": "Works with Spotify, YouTube in the browser, Apple Music, Tidal and other players\nthat appear in the "
              "Windows media flyout (next to the volume control). Nothing to set up.\nWhen nothing is playing, the "
              "screen is skipped in the rotation.",
        "zh": "支持 Spotify、浏览器中的 YouTube、Apple Music、Tidal 以及其他\n会显示在 Windows 媒体浮窗（音量控制旁）中的播放器。"
              "无需任何设置。\n没有播放时，该页面会在轮播中跳过。"},
    "Działa tylko na Windows 10/11": {"en": "Works only on Windows 10/11", "zh": "仅支持 Windows 10/11"},
    "TERAZ GRA": {"en": "NOW PLAYING", "zh": "正在播放"},
    "Pokazuj tylko, gdy coś gra (przy pauzie pomijaj)": {"en": "Show only while something plays (skip when paused)",
                                                         "zh": "仅在播放时显示（暂停时跳过）"},
    "MUZYKA": {"en": "MUSIC", "zh": "音乐"},
    "odtwarzanie": {"en": "playing", "zh": "播放中"},
    "pauza": {"en": "paused", "zh": "已暂停"},
    "niedostępne (tylko Windows)": {"en": "unavailable (Windows only)", "zh": "不可用（仅限 Windows）"},
    "nic nie gra": {"en": "nothing playing", "zh": "没有播放"},
    "Nazwa utworu": {"en": "Track title", "zh": "歌曲名称"},
    "Wykonawca": {"en": "Artist", "zh": "艺术家"},
    "Bardzo długi tytuł utworu, który się nie mieści": {"en": "A very long track title that doesn't fit at all",
                                                         "zh": "一个非常非常长、屏幕上完全放不下的歌曲标题"},
    "Ktoś": {"en": "Someone", "zh": "某人"},
    "Nic nie gra": {"en": "Nothing playing", "zh": "没有播放"},
    "Włącz muzykę w Spotify, przeglądarce albo innym odtwarzaczu": {
        "en": "Play music in Spotify, the browser or another player", "zh": "请在 Spotify、浏览器或其他播放器中播放音乐"},
    "Brak danych": {"en": "No data", "zh": "无数据"},
    "Nie udało się odczytać odtwarzacza": {"en": "Couldn't read the player", "zh": "无法读取播放器"},
    "z okładką": {"en": "with cover", "zh": "含封面"},
    "gra": {"en": "playing", "zh": "播放中"},

    # ------------------------------------------------------------------ newsy
    "Newsy": {"en": "News", "zh": "新闻"},
    "Karuzela najnowszych nagłówków z wybranych serwisów (RSS).": {
        "en": "A carousel of the latest headlines from chosen sites (RSS).", "zh": "所选网站最新标题的轮播（RSS）。"},
    "Każde pojawienie się ekranu pokazuje następny nagłówek.\nAdres RSS znajdziesz zwykle na stronie serwisu pod hasłem „RSS” albo „kanały RSS”.": {
        "en": "Each time the screen appears it shows the next headline.\nYou can usually find the RSS address on the "
              "site under \"RSS\" or \"RSS feeds\".",
        "zh": "每次显示该页面时会切换到下一条标题。\nRSS 地址通常可以在网站的“RSS”或“RSS 订阅”处找到。"},
    "Dodaj przynajmniej jeden kanał RSS": {"en": "Add at least one RSS feed", "zh": "请至少添加一个 RSS 源"},
    "NEWSY": {"en": "NEWS", "zh": "新闻"},
    "Kanały RSS (jeden na linię, opcjonalnie: Nazwa | adres)": {"en": "RSS feeds (one per line, optionally: Name | address)",
                                                                "zh": "RSS 源（每行一个，可写成：名称 | 地址）"},
    "Możesz dodać gotowe źródło z listy poniżej albo wkleić adres RSS dowolnego serwisu.": {
        "en": "You can add a ready-made source from the list below or paste the RSS address of any site.",
        "zh": "可以从下方列表添加现成来源，或粘贴任意网站的 RSS 地址。"},
    "Ile nagłówków w karuzeli": {"en": "Headlines in the carousel", "zh": "轮播标题数量"},
    "Pomijaj starsze niż (godziny)": {"en": "Skip older than (hours)", "zh": "跳过早于（小时）"},
    "{n} nagłówków, teraz: {src}: {title}": {"en": "{n} headlines, now: {src}: {title}",
                                              "zh": "{n} 条标题，当前：{src}：{title}"},
    "Brak newsów": {"en": "No news", "zh": "没有新闻"},
    "Dodaj kanały RSS w ustawieniach": {"en": "Add RSS feeds in the settings", "zh": "请在设置中添加 RSS 源"},
    "brak newsów ({err})": {"en": "no news ({err})", "zh": "没有新闻（{err}）"},
    "brak newsów": {"en": "no news", "zh": "没有新闻"},
    "Sejm przyjął ustawę o nowych zasadach planowania przestrzennego w gminach": {
        "en": "Parliament passes a law on new spatial planning rules for municipalities",
        "zh": "议会通过关于市镇空间规划新规则的法律"},
    "Rekordowo ciepły grudzień? Synoptycy zapowiadają nawet 14 stopni na zachodzie kraju": {
        "en": "Record-warm December? Forecasters expect up to 14 degrees in the west",
        "zh": "创纪录的暖冬？气象学家预计西部气温最高可达 14 度"},
    "Nowy teleskop pokazał najodleglejszą galaktykę": {"en": "New telescope reveals the most distant galaxy yet",
                                                       "zh": "新望远镜拍到迄今最遥远的星系"},
    "Brak połączenia z serwisem": {"en": "Can't reach the site", "zh": "无法连接网站"},
    "Sprawdź adresy kanałów RSS": {"en": "Check the RSS feed addresses", "zh": "请检查 RSS 源地址"},
    "Brak świeżych newsów": {"en": "No fresh news", "zh": "没有最新新闻"},
    "Kanały nie mają nic nowego": {"en": "The feeds have nothing new", "zh": "订阅源没有新内容"},

    # ------------------------------------------------------------------ komputer
    "Komputer": {"en": "Computer", "zh": "电脑"},
    "Obciążenie i temperatury: CPU, GPU, RAM, VRAM albo dysk.": {"en": "Load and temperatures: CPU, GPU, RAM, VRAM or disk.",
                                                                 "zh": "负载和温度：CPU、GPU、内存、显存或磁盘。"},
    "Dysk": {"en": "Disk", "zh": "磁盘"},
    "KOMPUTER": {"en": "COMPUTER", "zh": "电脑"},
    "Nazwa w rogu ekranu (puste = nazwa komputera)": {"en": "Name in the corner (empty = computer name)",
                                                      "zh": "角落显示的名称（留空 = 电脑名称）"},
    "Dysk do pokazania (puste = C:\\)": {"en": "Disk to show (empty = C:\\)", "zh": "显示的磁盘（留空 = C:\\）"},
    "Np. D:\\ - widoczny, gdy brak danych o karcie graficznej.": {
        "en": "E.g. D:\\ - shown when there's no graphics card data.", "zh": "例如 D:\\——在没有显卡数据时显示。"},
    "Odczytuj kartę NVIDIA (nvidia-smi)": {"en": "Read the NVIDIA card (nvidia-smi)", "zh": "读取 NVIDIA 显卡（nvidia-smi）"},
    "Dysk {d}:": {"en": "Disk {d}:", "zh": "磁盘 {d}:"},
    "Zainstaluj psutil: py -m pip install psutil": {"en": "Install psutil: py -m pip install psutil",
                                                    "zh": "请安装 psutil：py -m pip install psutil"},
    "źródła: {s}": {"en": "sources: {s}", "zh": "来源：{s}"},

    "Adres LibreHardwareMonitor (opcjonalnie)": {"en": "LibreHardwareMonitor address (optional)",
                                                 "zh": "LibreHardwareMonitor 地址（可选）"},
    "Puste = nie używaj. Np. http://127.0.0.1:8085/data.json": {
        "en": "Empty = don't use. E.g. http://127.0.0.1:8085/data.json", "zh": "留空 = 不使用。例如 http://127.0.0.1:8085/data.json"},

    # ------------------------------------------------------------------ pogoda
    "Pogoda": {"en": "Weather", "zh": "天气"},
    "POGODA": {"en": "WEATHER", "zh": "天气"},
    "Pogoda teraz, opady w najbliższych godzinach i prognoza na 3 dni.": {
        "en": "Current weather, rain in the coming hours and a 3-day forecast.", "zh": "当前天气、未来几小时降水及 3 天预报。"},
    "Prognoza z Open-Meteo (modele krajowych służb meteorologicznych), bez klucza i rejestracji.\nStopka pokazuje, czy w ciągu 12 godzin spodziewać się deszczu albo śniegu.": {
        "en": "Forecast from Open-Meteo (national weather service models), no key or sign-up needed.\nThe footer shows "
              "whether rain or snow is expected within 12 hours.",
        "zh": "预报来自 Open-Meteo（各国气象部门的模型），无需密钥或注册。\n底部显示 12 小时内是否会有雨或雪。"},
    "Stopnie Fahrenheita i mph": {"en": "Fahrenheit and mph", "zh": "华氏度和英里/小时"},
    "bez opadów przez 12 h": {"en": "no rain for 12 h", "zh": "12 小时内无降水"},
    "opady przez najbliższe godziny": {"en": "rain for the next few hours", "zh": "未来几小时有降水"},
    "opady do ok. {h}:00": {"en": "rain until ~{h}:00", "zh": "降水持续到约 {h}:00"},
    "{what} ok. {h}:00 ({p}%)": {"en": "{what} ~{h}:00 ({p}%)", "zh": "约 {h}:00 有{what}（{p}%）"},
    "opady": {"en": "rain", "zh": "降水"},
    "śnieg": {"en": "snow", "zh": "降雪"},
    "odczuwalna {t}": {"en": "feels like {t}", "zh": "体感 {t}"},
    "wiatr {v} {u}": {"en": "wind {v} {u}", "zh": "风速 {v} {u}"},
    "Bezchmurnie": {"en": "Clear", "zh": "晴"},
    "Przeważnie pogodnie": {"en": "Mostly clear", "zh": "大部晴朗"},
    "Częściowe zachmurzenie": {"en": "Partly cloudy", "zh": "多云间晴"},
    "Pochmurno": {"en": "Overcast", "zh": "阴"},
    "Mgła": {"en": "Fog", "zh": "雾"},
    "Szadź i mgła": {"en": "Freezing fog", "zh": "冻雾"},
    "Mżawka": {"en": "Drizzle", "zh": "毛毛雨"},
    "Gęsta mżawka": {"en": "Heavy drizzle", "zh": "较强毛毛雨"},
    "Marznąca mżawka": {"en": "Freezing drizzle", "zh": "冻毛毛雨"},
    "Słaby deszcz": {"en": "Light rain", "zh": "小雨"},
    "Deszcz": {"en": "Rain", "zh": "中雨"},
    "Ulewa": {"en": "Heavy rain", "zh": "大雨"},
    "Marznący deszcz": {"en": "Freezing rain", "zh": "冻雨"},
    "Słaby śnieg": {"en": "Light snow", "zh": "小雪"},
    "Śnieg": {"en": "Snow", "zh": "中雪"},
    "Intensywny śnieg": {"en": "Heavy snow", "zh": "大雪"},
    "Ziarna śniegu": {"en": "Snow grains", "zh": "米雪"},
    "Przelotny deszcz": {"en": "Rain showers", "zh": "阵雨"},
    "Przelotny śnieg": {"en": "Snow showers", "zh": "阵雪"},
    "Burza": {"en": "Thunderstorm", "zh": "雷雨"},
    "Burza z gradem": {"en": "Thunderstorm with hail", "zh": "雷雨伴冰雹"},

    # ------------------------------------------------------------------ obrazki i GIF-y
    "Obrazki i GIF-y": {"en": "Pictures & GIFs", "zh": "图片和 GIF"},
    "OBRAZKI": {"en": "PICTURES", "zh": "图片"},
    "Twoje zdjęcia i animowane GIF-y - z dysku, z folderu albo z internetu.": {
        "en": "Your photos and animated GIFs - from your disk, a folder or the web.",
        "zh": "你的照片和动图 GIF——来自硬盘、文件夹或网络。"},
    "Za każdym razem, gdy przychodzi kolej tego ekranu, pokazuje się następny obrazek z listy.\nAnimowane GIF-y odtwarza sam SmallTV - aplikacja wysyła każdy tylko raz, potem tylko go przełącza.\nEkran ma mało pamięci (ok. 1 MB), dlatego najlepiej sprawdzają się 2-4 krótkie GIF-y.\nZdjęć może być dowolnie dużo - wysyłane są po kolei jako małe pliki JPG.": {
        "en": "Each time this screen's turn comes, the next picture from the list is shown.\nThe SmallTV plays "
              "animated GIFs by itself - the app sends each one only once and then just switches to it.\nThe screen "
              "has little memory (about 1 MB), so 2-4 short GIFs work best.\nYou can have as many photos as you "
              "like - they are sent one by one as small JPG files.",
        "zh": "每次轮到此页面时，会显示列表中的下一张图片。\nSmallTV 会自行播放动图 GIF——应用只发送一次，之后只需切换。\n"
              "屏幕内存很小（约 1 MB），因此 2-4 个简短的 GIF 效果最好。\n照片数量不限——它们会以小 JPG 文件逐张发送。"},
    "Szukaj GIF-ów na Giphy": {"en": "Find GIFs on Giphy", "zh": "在 Giphy 上找 GIF"},
    "Dodaj obrazki albo GIF-y": {"en": "Add pictures or GIFs", "zh": "请添加图片或 GIF"},
    "Obrazki i GIF-y (jeden na linię: plik, folder albo link)": {
        "en": "Pictures and GIFs (one per line: file, folder or link)", "zh": "图片和 GIF（每行一个：文件、文件夹或链接）"},
    "Przycisk „Dodaj pliki…” niżej wpisze ścieżki za Ciebie. Folder = wszystkie obrazki w środku. Działają też linki do GIF-ów, np. ze strony Giphy.": {
        "en": "The \"Add files…\" button below fills in the paths for you. A folder = all pictures inside. Links to "
              "GIFs work too, e.g. from Giphy.",
        "zh": "下方的“添加文件…”按钮会自动填写路径。文件夹 = 其中的所有图片。也支持 GIF 链接，例如来自 Giphy。"},
    "Jak długo pokazywać jeden obrazek (sekundy, 0 = jak inne ekrany)": {
        "en": "How long to show one picture (seconds, 0 = like other screens)", "zh": "每张图片显示时长（秒，0 = 与其他页面相同）"},
    "Przycinaj do kwadratu (wyłączone = cały obrazek z czarnymi pasami)": {
        "en": "Crop to a square (off = whole picture with black bars)", "zh": "裁剪为正方形（关闭 = 完整图片加黑边）"},
    "Losowa kolejność": {"en": "Shuffle", "zh": "随机顺序"},
    "Największy GIF na ekranie (KB)": {"en": "Largest GIF on the screen (KB)", "zh": "屏幕上 GIF 的最大大小（KB）"},
    "Ekran ma ok. 1 MB na wszystkie pliki. Większe GIF-y aplikacja sama zmniejsza (mniej kolorów i klatek).": {
        "en": "The screen has about 1 MB for all files. The app shrinks bigger GIFs by itself (fewer colors and frames).",
        "zh": "屏幕所有文件共约 1 MB 空间。较大的 GIF 会被应用自动缩小（减少颜色和帧数）。"},
    "Nie ma pliku": {"en": "File not found", "zh": "找不到文件"},
    "Plik jest za duży": {"en": "File is too large", "zh": "文件太大"},
    "Pusty GIF": {"en": "Empty GIF", "zh": "空的 GIF"},
    "{n} plików, w tym GIF-ów: {g}": {"en": "{n} files, GIFs: {g}", "zh": "{n} 个文件，其中 GIF：{g}"},
    "Nie mogę odczytać obrazka": {"en": "Can't read the picture", "zh": "无法读取图片"},
    "Nie mogę wczytać obrazka": {"en": "Can't load the picture", "zh": "无法加载图片"},
    "Brak obrazków": {"en": "No pictures", "zh": "没有图片"},
    "Folder jest pusty albo pliki nie istnieją": {"en": "The folder is empty or the files don't exist",
                                                  "zh": "文件夹为空或文件不存在"},
    "teraz": {"en": "now", "zh": "当前"},
    "GIF po zakończeniu zadania (opcjonalnie)": {"en": "GIF when a task is done (optional)", "zh": "任务完成时的 GIF（可选）"},
    "Zamiast planszy „Gotowe!” ekran odtworzy wybrany GIF albo obrazek. Puste = zwykła plansza.": {
        "en": "Instead of the \"Done!\" card the screen plays the chosen GIF or picture. Empty = the usual card.",
        "zh": "屏幕将播放所选的 GIF 或图片，代替“完成！”提示。留空 = 普通提示。"},
    "GIF, gdy Claude czeka na Ciebie (opcjonalnie)": {"en": "GIF when Claude is waiting for you (optional)",
                                                       "zh": "Claude 等待你时的 GIF（可选）"},
    "Dodaj pliki…": {"en": "Add files…", "zh": "添加文件…"},
    "Dodaj folder…": {"en": "Add folder…", "zh": "添加文件夹…"},
    "Wybierz…": {"en": "Choose…", "zh": "选择…"},
    "GIF-y razem {kb} KB - ekran może ich nie pomieścić (ma ok. 600 KB wolnego)": {
        "en": "GIFs total {kb} KB - the screen may not fit them (about 600 KB free)",
        "zh": "GIF 共 {kb} KB——屏幕可能放不下（约 600 KB 可用）"},

    # ------------------------------------------------------------------ BIG DATE
    "BIG DATE": {"en": "BIG DATE", "zh": "大日期"},
    "Duży dzień miesiąca na klapkach jak w zegarze HTC, pod spodem miesiąc i rok.": {
        "en": "A big day of the month on flip cards like the old HTC clock, with month and year below.",
        "zh": "像旧款 HTC 翻页时钟一样的大号日期，下方显示月份和年份。"},
    "Pokazuj dzień tygodnia nad datą": {"en": "Show the weekday above the date", "zh": "在日期上方显示星期"},
    "Niedziela w kolorze": {"en": "Sunday in color", "zh": "星期日彩色显示"},

    # ------------------------------------------------------------------ czujnik CPU
    "Obciążenie CPU, RAM i dysk oraz temperatura, obciążenie i pamięć karty graficznej (NVIDIA, AMD, Intel)\ndziałają od razu - aplikacja czyta je z Windows, tak jak Menedżer zadań.\nTemperatura procesora: Windows podaje ją zwykłym programom tylko na części laptopów. Przycisk\n„Włącz temperaturę CPU” powyżej instaluje wbudowany czujnik (sterownik PawnIO, ten sam co\nw LibreHardwareMonitor) - Windows raz zapyta o zgodę administratora, potem działa samo.": {
        "en": "CPU load, RAM and disk, plus graphics card temperature, load and memory (NVIDIA, AMD, Intel)\nwork right "
              "away - the app reads them from Windows, just like Task Manager.\nCPU temperature: Windows only gives it "
              "to regular programs on some laptops. The\n\"Enable CPU temperature\" button above installs the built-in "
              "sensor (the PawnIO driver, the same as\nin LibreHardwareMonitor) - Windows asks once for administrator "
              "approval, then it works by itself.",
        "zh": "CPU 负载、内存和磁盘，以及显卡（NVIDIA、AMD、Intel）的温度、负载和显存\n可直接使用——应用像任务管理器一样从 Windows 读取。\n"
              "CPU 温度：Windows 只在部分笔记本电脑上向普通程序提供。上方的\n“启用 CPU 温度”按钮会安装内置传感器（PawnIO 驱动，与\n"
              "LibreHardwareMonitor 相同）——Windows 只会请求一次管理员批准，之后自动运行。"},
    "Logowanie wygasło": {"en": "Sign-in expired", "zh": "登录已过期"},
    "Uruchom claude - odświeży logowanie": {"en": "Run claude - it will refresh the sign-in", "zh": "运行 claude——它会刷新登录"},
    "temp. CPU: włącz czujnik w ustawieniach": {"en": "CPU temp: enable the sensor in settings", "zh": "CPU 温度：请在设置中启用传感器"},
    "czujnik SmallTV": {"en": "SmallTV sensor", "zh": "SmallTV 传感器"},
    "Włączony - czujnik startuje…": {"en": "Enabled - the sensor is starting…", "zh": "已启用——传感器正在启动…"},
    "Wyłączony. Bez niego temperatura CPU jest widoczna tylko, jeśli Windows sam ją podaje.": {
        "en": "Disabled. Without it the CPU temperature only shows if Windows provides it by itself.",
        "zh": "已关闭。没有它时，只有 Windows 自行提供时才会显示 CPU 温度。"},
    "Temperatura procesora": {"en": "CPU temperature", "zh": "CPU 温度"},
    "Sprawdzam…": {"en": "Checking…", "zh": "正在检查…"},
    "Wyłącz": {"en": "Disable", "zh": "关闭"},
    "Działa: {info}": {"en": "Working: {info}", "zh": "运行中：{info}"},
    "Czujnik działa, ale nie znalazł temperatury procesora: {info}": {
        "en": "The sensor runs but found no CPU temperature: {info}", "zh": "传感器在运行，但未找到 CPU 温度：{info}"},
    "Błąd czujnika: {info}": {"en": "Sensor error: {info}", "zh": "传感器错误：{info}"},
    "Czekam na zgodę Windows i instaluję… (do minuty)": {"en": "Waiting for Windows approval and installing… (up to a minute)",
                                                         "zh": "正在等待 Windows 批准并安装…（最多一分钟）"},
    "Usuwam…": {"en": "Removing…", "zh": "正在移除…"},
    "Włącz temperaturę CPU": {"en": "Enable CPU temperature", "zh": "启用 CPU 温度"},
    "Windows zapyta raz o zgodę administratora. Aplikacja zainstaluje podpisany sterownik czujników PawnIO i małego pomocnika, który startuje razem z Windows i podaje temperaturę tylko na tym komputerze. „Wyłącz” usuwa oba.": {
        "en": "Windows asks once for administrator approval. The app installs the signed PawnIO sensor driver and a small "
              "helper that starts with Windows and shares the temperature only on this computer. \"Disable\" removes both.",
        "zh": "Windows 会请求一次管理员批准。应用将安装已签名的 PawnIO 传感器驱动和一个随 Windows 启动的小助手，"
              "温度只在本机内提供。“关闭”会同时移除两者。"},
    "Anulowano - Windows nie dostał zgody.": {"en": "Cancelled - Windows did not get approval.", "zh": "已取消——Windows 未获得批准。"},

    # ------------------------------------------------------------------ Steam
    "OFFLINE": {"en": "OFFLINE", "zh": "离线"},
    "ONLINE": {"en": "ONLINE", "zh": "在线"},
    "ZAJĘTY": {"en": "BUSY", "zh": "忙碌"},
    "ZW": {"en": "AWAY", "zh": "离开"},
    "DRZEMKA": {"en": "SNOOZE", "zh": "打盹"},
    "Steam": {"en": "Steam", "zh": "Steam"},
    "Gra, w którą grasz teraz albo grałeś ostatnio, z okładką i godzinami.": {
        "en": "The game you're playing now or played last, with its cover and hours.",
        "zh": "你正在玩或最近玩过的游戏，附封面和时长。"},
    "1. Wejdź na stronę klucza API (przycisk niżej), zaloguj się, jako domenę wpisz np. localhost.\n2. Skopiuj klucz i link do swojego profilu Steam do pól powyżej.\n3. W Steamie: Edytuj profil → Ustawienia prywatności → Szczegóły gier: Publiczne.\nOkładki gier są brane z folderu Steama albo pobierane ze sklepu.": {
        "en": "1. Open the API key page (button below), sign in and enter e.g. localhost as the domain.\n2. Copy the key "
              "and the link to your Steam profile into the fields above.\n3. In Steam: Edit Profile → Privacy Settings → "
              "Game details: Public.\nGame covers are taken from the Steam folder or downloaded from the store.",
        "zh": "1. 打开 API 密钥页面（下方按钮），登录后域名可填写 localhost。\n2. 将密钥和你的 Steam 个人资料链接复制到上方字段。\n"
              "3. 在 Steam 中：编辑个人资料 → 隐私设置 → 游戏详情：公开。\n游戏封面取自 Steam 文件夹或从商店下载。"},
    "Zdobądź klucz Steam API": {"en": "Get a Steam API key", "zh": "获取 Steam API 密钥"},
    "Wpisz klucz Steam API": {"en": "Enter the Steam API key", "zh": "请输入 Steam API 密钥"},
    "Wpisz link do profilu Steam": {"en": "Enter your Steam profile link", "zh": "请输入 Steam 个人资料链接"},
    "{n} h": {"en": "{n} h", "zh": "{n} 小时"},
    "{n} min": {"en": "{n} min", "zh": "{n} 分钟"},
    "2 TYGODNIE": {"en": "2 WEEKS", "zh": "两周"},
    "ŁĄCZNIE": {"en": "TOTAL", "zh": "总计"},
    "Klucz Steam Web API": {"en": "Steam Web API key", "zh": "Steam Web API 密钥"},
    "Twój profil Steam (link)": {"en": "Your Steam profile (link)", "zh": "你的 Steam 个人资料（链接）"},
    "Np. https://steamcommunity.com/id/twoja-nazwa/": {"en": "E.g. https://steamcommunity.com/id/your-name/",
                                                       "zh": "例如：https://steamcommunity.com/id/your-name/"},
    "Odświeżanie godzin (sekundy)": {"en": "Hours refresh (seconds)", "zh": "时长刷新间隔（秒）"},
    "W GRZE": {"en": "IN GAME", "zh": "游戏中"},
    "Brak ostatnich gier": {"en": "No recent games", "zh": "没有最近玩过的游戏"},
    "Steam nie zwrócił żadnej gry. Czy szczegóły gier są publiczne?": {
        "en": "Steam returned no games. Are your game details public?", "zh": "Steam 未返回任何游戏。游戏详情是否公开？"},
    "GRASZ TERAZ": {"en": "PLAYING NOW", "zh": "正在玩"},
    "gra teraz": {"en": "playing now", "zh": "正在玩"},
    "2 tyg. {a}, łącznie {b}; biblioteka: {c}": {"en": "2 wks {a}, total {b}; library: {c}",
                                                  "zh": "两周 {a}，总计 {b}；游戏库：{c}"},
    "Nie znaleziono profilu": {"en": "Profile not found", "zh": "未找到个人资料"},
    "Sprawdź steam.profile (link do profilu albo SteamID64)": {"en": "Check steam.profile (profile link or SteamID64)",
                                                               "zh": "请检查 steam.profile（个人资料链接或 SteamID64）"},
    "Sprawdź steam.profile w config.json": {"en": "Check steam.profile in config.json",
                                            "zh": "请检查 config.json 中的 steam.profile"},
    "OSTATNIO GRANE": {"en": "RECENTLY PLAYED", "zh": "最近玩过"},
    "{games} · {hours} w bibliotece": {"en": "{games} · {hours} in library", "zh": "{games} · 游戏库共 {hours}"},
    "Steam nieskonfigurowany": {"en": "Steam not set up", "zh": "Steam 未配置"},
    "Wpisz klucz API i profil w ustawieniach": {"en": "Enter the API key and profile in the settings",
                                                "zh": "请在设置中输入 API 密钥和个人资料"},
    "brak gier": {"en": "no games", "zh": "没有游戏"},
    "Profil prywatny": {"en": "Private profile", "zh": "个人资料未公开"},
    "Steam: Edytuj profil → Prywatność → Szczegóły gier: Publiczne": {
        "en": "Steam: Edit Profile → Privacy → Game details: Public", "zh": "Steam：编辑个人资料 → 隐私 → 游戏详情：公开"},
    "Błąd Steam {code}": {"en": "Steam error {code}", "zh": "Steam 错误 {code}"},
    "Dziwna odpowiedź Steam": {"en": "Unexpected Steam response", "zh": "Steam 返回异常"},
    "Błąd Steam": {"en": "Steam error", "zh": "Steam 错误"},
    "Zły klucz Steam": {"en": "Invalid Steam key", "zh": "Steam 密钥无效"},
    "Sprawdź steam.api_key w config.json": {"en": "Check steam.api_key in config.json",
                                            "zh": "请检查 config.json 中的 steam.api_key"},
    "Steam: za często": {"en": "Steam: too many requests", "zh": "Steam：请求过于频繁"},

    # ------------------------------------------------------------------ tray
    "Ustawienia…": {"en": "Settings…", "zh": "设置…"},
    "Pokaż teraz": {"en": "Show now", "zh": "立即显示"},
    "Wstrzymaj wyświetlanie": {"en": "Pause display", "zh": "暂停显示"},
    "Uruchamiaj z Windows": {"en": "Start with Windows", "zh": "随 Windows 启动"},
    "Otwórz folder z logami": {"en": "Open log folder", "zh": "打开日志文件夹"},
    "Zakończ": {"en": "Quit", "zh": "退出"},
    "(brak skonfigurowanych ekranów)": {"en": "(no screens set up)", "zh": "（没有已配置的页面）"},

    # ------------------------------------------------------------------ okno ustawień
    "Systemowy": {"en": "System", "zh": "跟随系统"},
    "Jasny": {"en": "Light", "zh": "浅色"},
    "Ciemny": {"en": "Dark", "zh": "深色"},
    "Adres IP ekranu": {"en": "Screen IP address", "zh": "屏幕 IP 地址"},
    "Każdy ekran wyświetlaj przez (sekundy)": {"en": "Show each screen for (seconds)", "zh": "每个页面显示时长（秒）"},
    "Pokazuj powiadomienia z Claude Code na ekranie": {"en": "Show Claude Code notifications on the screen",
                                                       "zh": "在屏幕上显示 Claude Code 通知"},
    "Gdy Claude skończy zadanie": {"en": "When Claude finishes a task", "zh": "Claude 完成任务时"},
    "Gdy Claude czeka na Twoją zgodę albo odpowiedź": {"en": "When Claude is waiting for your approval or reply",
                                                       "zh": "Claude 等待你的批准或回复时"},
    "Jak długo pokazywać powiadomienie (sekundy)": {"en": "How long to show a notification (seconds)",
                                                    "zh": "通知显示时长（秒）"},
    "PODGLĄD": {"en": "PREVIEW", "zh": "预览"},
    "{app} - ustawienia": {"en": "{app} - settings", "zh": "{app} - 设置"},
    "Pobieram dane…": {"en": "Fetching data…", "zh": "正在获取数据…"},
    "Pokazuję „{name}” przez minutę…": {"en": "Showing \"{name}\" for a minute…", "zh": "正在显示“{name}”一分钟…"},
    "Wysłano przykładowe powiadomienie na ekran.": {"en": "Sent a sample notification to the screen.",
                                                    "zh": "已向屏幕发送示例通知。"},
    "Szukam ekranu w sieci… (to potrwa do 30 sekund)": {"en": "Looking for the screen on the network… (up to 30 seconds)",
                                                        "zh": "正在网络中查找屏幕…（最多 30 秒）"},
    "Łączę się z {addr}…": {"en": "Connecting to {addr}…", "zh": "正在连接 {addr}…"},
    "Ogólne": {"en": "General", "zh": "常规"},
    "Ekran SmallTV": {"en": "SmallTV screen", "zh": "SmallTV 屏幕"},
    "Znajdź automatycznie": {"en": "Find automatically", "zh": "自动查找"},
    "Wyślij ekran testowy": {"en": "Send test screen", "zh": "发送测试画面"},
    "Ekrany i ich kolejność": {"en": "Screens and their order", "zh": "页面及顺序"},
    "Wyświetlanie": {"en": "Display", "zh": "显示"},
    "System": {"en": "System", "zh": "系统"},
    "Uruchamiaj przy starcie Windows (w tle, z ikoną przy zegarze)": {
        "en": "Start with Windows (in the background, with an icon next to the clock)",
        "zh": "随 Windows 启动（在后台运行，时钟旁显示图标）"},
    "Podgląd": {"en": "Preview", "zh": "预览"},
    "Kliknij „Odśwież podgląd”": {"en": "Click \"Refresh preview\"", "zh": "请点击“刷新预览”"},
    "Najpierw uzupełnij ustawienia: {hint}": {"en": "Complete the settings first: {hint}", "zh": "请先完成设置：{hint}"},
    "Powiadomienia Claude Code": {"en": "Claude Code alerts", "zh": "Claude Code 通知"},
    "Jeszcze nie zainstalowane.": {"en": "Not installed yet.", "zh": "尚未安装。"},
    "Gotowe. Powiadomienia dopisane do:\n{path}\n\nUruchom ponownie otwarte sesje Claude Code.": {
        "en": "Done. Notifications added to:\n{path}\n\nRestart any open Claude Code sessions.",
        "zh": "完成。通知已写入：\n{path}\n\n请重新启动已打开的 Claude Code 会话。"},
    "przykład": {"en": "example", "zh": "示例"},
    "O programie": {"en": "About", "zh": "关于"},
    "Licencja: {name}": {"en": "License: {name}", "zh": "许可证：{name}"},
    "Wykorzystane składniki": {"en": "Third-party components", "zh": "使用的组件"},
    "Błąd wyszukiwania: {err}": {"en": "Search error: {err}", "zh": "查找出错：{err}"},
    "Najpierw wpisz adres albo kliknij „Znajdź automatycznie”.": {
        "en": "Enter an address first or click \"Find automatically\".", "zh": "请先输入地址或点击“自动查找”。"},
    "Zapisać zmiany?": {"en": "Save changes?", "zh": "保存更改吗？"},
    "Zaawansowane": {"en": "Advanced", "zh": "高级"},
    "Jak to ustawić": {"en": "How to set it up", "zh": "如何设置"},
    "Zainstalowane w {path}": {"en": "Installed in {path}", "zh": "已安装到 {path}"},
    "Nie udało się zapisać ustawień Claude Code:\n{err}": {"en": "Couldn't save Claude Code settings:\n{err}",
                                                           "zh": "无法保存 Claude Code 设置：\n{err}"},
    "Usunięto powiadomienia z Claude Code.": {"en": "Removed notifications from Claude Code.",
                                              "zh": "已从 Claude Code 移除通知。"},
    "Nie było czego usuwać.": {"en": "There was nothing to remove.", "zh": "没有需要移除的内容。"},
    "Nie udało się:\n{err}": {"en": "That didn't work:\n{err}", "zh": "操作失败：\n{err}"},
    "Połączenie działa!": {"en": "Connection works!", "zh": "连接成功！"},
    "Działa! Na ekranie powinna być plansza „OK” (model: {model}). Jeśli jej nie widać, przełącz ekran na album zdjęć przyciskiem na obudowie.": {
        "en": "It works! The screen should show an \"OK\" card (model: {model}). If you don't see it, switch the screen "
              "to the photo album with the button on its case.",
        "zh": "成功！屏幕上应显示“OK”画面（型号：{model}）。如果没有看到，请用机身上的按钮把屏幕切换到相册模式。"},
    "Aplikacja sama znalazła ekran: {addr}": {"en": "The app found the screen by itself: {addr}",
                                              "zh": "应用已自动找到屏幕：{addr}"},
    "Stan: {text}": {"en": "Status: {text}", "zh": "状态：{text}"},
    "Zapisano.": {"en": "Saved.", "zh": "已保存。"},
    "Nie udało się zapisać ustawień:\n{err}": {"en": "Couldn't save the settings:\n{err}", "zh": "无法保存设置：\n{err}"},
    "Zapisz i zamknij": {"en": "Save and close", "zh": "保存并关闭"},
    "Zapisz": {"en": "Save", "zh": "保存"},
    "Anuluj": {"en": "Cancel", "zh": "取消"},
    "Wygląd okna:": {"en": "Window theme:", "zh": "窗口外观："},
    "Ekran musi być w tym samym Wi-Fi co komputer. Sieć GIFTV służy tylko do pierwszej konfiguracji ekranu i potem znika - tak ma być. Ekran musi być w trybie albumu zdjęć.": {
        "en": "The screen has to be on the same Wi-Fi as the computer. The GIFTV network is only for the screen's first "
              "setup and then disappears - that's expected. The screen must be in photo album mode.",
        "zh": "屏幕必须与电脑连接同一个 Wi-Fi。GIFTV 网络仅用于屏幕的首次配置，之后会消失——这是正常的。屏幕必须处于相册模式。"},
    "{hint} (zakładka „{tab}”)": {"en": "{hint} (\"{tab}\" tab)", "zh": "{hint}（“{tab}”标签页）"},
    "Wyświetlaj ten ekran": {"en": "Show this screen", "zh": "显示此页面"},
    "Odśwież podgląd": {"en": "Refresh preview", "zh": "刷新预览"},
    "Pokaż teraz na SmallTV": {"en": "Show now on SmallTV", "zh": "立即在 SmallTV 上显示"},
    "Gotowe źródła:": {"en": "Ready-made sources:", "zh": "现成来源："},
    "Dodaj": {"en": "Add", "zh": "添加"},
    "Powiadomienia z Claude Code": {"en": "Notifications from Claude Code", "zh": "来自 Claude Code 的通知"},
    "Gdy Claude Code skończy zadanie albo poprosi o zgodę, ekran od razu przerywa rotację i pokazuje planszę z nazwą projektu.": {
        "en": "When Claude Code finishes a task or asks for approval, the screen interrupts the rotation right away and "
              "shows a card with the project name.",
        "zh": "当 Claude Code 完成任务或请求批准时，屏幕会立即中断轮播并显示带有项目名称的提示。"},
    "Zainstaluj w Claude Code": {"en": "Install in Claude Code", "zh": "安装到 Claude Code"},
    "Usuń z Claude Code": {"en": "Remove from Claude Code", "zh": "从 Claude Code 移除"},
    "Pokaż przykład na ekranie": {"en": "Show an example on the screen", "zh": "在屏幕上显示示例"},
    "„Zainstaluj” dopisuje do ustawień Claude Code (plik .claude\\settings.json w Twoim folderze użytkownika) dwa krótkie polecenia, które przy zakończeniu zadania albo prośbie o zgodę wysyłają sygnał do tej aplikacji. Inne ustawienia zostają nietknięte, a przed pierwszą zmianą powstaje kopia settings.json.bak-smalltv. Już otwarte sesje Claude Code uruchom ponownie.": {
        "en": "\"Install\" adds two short commands to the Claude Code settings (the .claude\\settings.json file in your "
              "user folder) that signal this app when a task finishes or approval is requested. Other settings stay "
              "untouched, and a settings.json.bak-smalltv backup is made before the first change. Restart any Claude "
              "Code sessions that are already open.",
        "zh": "“安装”会在 Claude Code 设置（用户文件夹中的 .claude\\settings.json 文件）中添加两条简短命令，在任务完成或请求批准时"
              "向本应用发送信号。其他设置保持不变，首次修改前会创建备份 settings.json.bak-smalltv。请重新启动已打开的 Claude Code 会话。"},
    "Wersja {v}": {"en": "Version {v}", "zh": "版本 {v}"},
    "Autor:": {"en": "Author:", "zh": "作者："},
    "Aplikacja zamienia ekran GeekMagic SmallTV Pro w tablicę informacyjną: limity Claude, stan komputera, muzyka, newsy, Steam, kalendarz, powietrze i GitHub.": {
        "en": "Turns the GeekMagic SmallTV Pro into an info board: Claude limits, computer status, music, news, Steam, "
              "calendar, air quality and GitHub.",
        "zh": "把 GeekMagic SmallTV Pro 变成信息看板：Claude 限额、电脑状态、音乐、新闻、Steam、日历、空气质量和 GitHub。"},
    "Strona projektu na GitHubie": {"en": "Project page on GitHub", "zh": "GitHub 项目主页"},
    "Pobierz najnowszą wersję": {"en": "Download the latest version", "zh": "下载最新版本"},
    "Zgłoś problem": {"en": "Report a problem", "zh": "报告问题"},
    "To wolne i otwarte oprogramowanie. Możesz je używać, kopiować, zmieniać i rozpowszechniać - także komercyjnie - pod warunkiem zachowania informacji o autorze i treści licencji. Program jest dostarczany bez gwarancji.": {
        "en": "This is free and open-source software. You may use, copy, modify and distribute it - commercially too - as "
              "long as you keep the author notice and the license text. The program comes with no warranty.",
        "zh": "这是自由开源软件。你可以使用、复制、修改和分发（包括商业用途），只需保留作者信息和许可证文本。本程序不提供任何担保。"},
    "Dane o powietrzu: Open-Meteo.com (CC BY 4.0), Copernicus CAMS.": {
        "en": "Air quality data: Open-Meteo.com (CC BY 4.0), Copernicus CAMS.",
        "zh": "空气质量数据：Open-Meteo.com（CC BY 4.0）、Copernicus CAMS。"},
    "Znaleziono ekran: {addr}. Kliknij „Zapisz”.": {"en": "Found the screen: {addr}. Click \"Save\".",
                                                    "zh": "已找到屏幕：{addr}。请点击“保存”。"},
    "Znaleziono kilka ekranów: {list}. Wpisano pierwszy - zmień, jeśli to nie ten.": {
        "en": "Found several screens: {list}. The first one was filled in - change it if it's the wrong one.",
        "zh": "找到多个屏幕：{list}。已填入第一个——如果不对请修改。"},
    "Nie znaleziono ekranu. Sprawdź, czy ekran jest włączony i w tym samym Wi-Fi co komputer (nie w sieci dla gości), i spróbuj ponownie. Adres możesz też odczytać w panelu routera.": {
        "en": "Screen not found. Check that it's on and on the same Wi-Fi as the computer (not a guest network), then "
              "try again. You can also look up its address in your router's admin page.",
        "zh": "未找到屏幕。请确认屏幕已开启，并与电脑连接同一个 Wi-Fi（不是访客网络），然后重试。也可以在路由器管理页面中查看其地址。"},
    "Błąd: {err}": {"en": "Error: {err}", "zh": "错误：{err}"},
    "Brak ustawień": {"en": "Missing settings", "zh": "缺少设置"},
    "ekran {addr}": {"en": "screen {addr}", "zh": "屏幕 {addr}"},
    "teraz pomijany w rotacji": {"en": "skipped in the rotation right now", "zh": "当前在轮播中跳过"},
}
