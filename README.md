# Bible PDF Builder

Інструменти для створення друкованих HTML і PDF видань Біблії. Кожен переклад матиме власну реалізацію, конфігурацію та стилі; наразі доданий переклад Куліша. Спільну логіку між перекладами можна винести окремо, коли це стане потрібним.

## Структура проєкту

```text
.
├── pyproject.toml
├── .python-version              # Python 3.13
├── poetry.lock                 # створюється командою poetry lock
├── Makefile                    # команди kulish-render-html / kulish-render-pdf
├── README.md
├── sources/
│   ├── bible/                  # вихідний HTML тексту Куліша
│   └── cross-references/       # дані перехресних посилань
├── src/kulish/
│   ├── builder/
│   │   ├── config.py           # конфігурація перекладу
│   │   ├── print_profiles.py    # формати сторінок, поля, шрифти та відступи
│   │   ├── renderer.py         # перетворення вихідного HTML
│   │   └── templates.py        # HTML-шаблони
│   ├── scripts/
│   │   ├── render_html.py      # створення HTML для друку
│   │   └── render_pdf.py       # запуск PrinceXML
│   └── styles/                 # стилі та словник переносів uk для PrinceXML
│       ├── styles.css
│       ├── hyph-uk.pat
│       └── HYPH-UK-NOTICE.txt  # атрибуція шаблонів переносів
├── html/                       # згенерований HTML
└── pdf/                        # згенерований PDF
```

## Вимоги

- Python 3.13 (версія вказана у `.python-version` і обмежена в `pyproject.toml`).
- [Poetry](https://python-poetry.org/docs/#installation) для керування Python-залежностями.
- GNU Make для коротких команд з Makefile.
- PrinceXML для створення PDF. Це окрема програма; Poetry її не встановлює. Команда `prince` має бути доступна в `PATH`. Українські шаблони переносів для PrinceXML постачаються в `src/kulish/styles/hyph-uk.pat`.
- Для найкращого відтворення верстки бажано встановити Gentium Book Plus; CSS має запасні шрифти.

## Встановлення

Переконайтеся, що Python 3.13 встановлений. Якщо Poetry не вибрала його автоматично, вкажіть інтерпретатор із `.python-version`, а тоді встановіть залежності та пакет:

```bash
poetry env use "$(cat .python-version)"
poetry install
```

Для повторюваного встановлення зберігайте `poetry.lock` у системі контролю версій. Створити чи оновити lock-файл можна командою `poetry lock`.

Перевірте наявність інструментів:

```bash
poetry run python --version
make --version
prince --version
```

## Створення HTML та PDF

Команди Make запускаються з кореня проєкту. Виклик `make` без аргументів і `make help` показують довідку:

```bash
make
make help
make kulish-render-html
make kulish-render-pdf
```

`kulish-render-html` створює `html/kulish_bible_print.html` із `sources/bible/kulish_pulyuj_1905_corrected.html`. `kulish-render-pdf` спочатку виконує HTML-етап, а потім створює `pdf/kulish_bible.pdf` за допомогою PrinceXML із JavaScript для динамічних колонтитулів.

Шляхи джерела та результатів для перекладу Куліша можна перевизначити при виклику Make:

```bash
make kulish-render-html KULISH_SOURCE=path/to/source.html KULISH_HTML_OUTPUT=html/edition.html
make kulish-render-pdf KULISH_SOURCE=path/to/source.html KULISH_HTML_OUTPUT=html/edition.html KULISH_PDF_OUTPUT=pdf/edition.pdf
```

CLI-довідка:

```bash
poetry run kulish-render-html --help
poetry run kulish-render-pdf --help
```

За замовчуванням для HTML використовується `src/kulish/styles/styles.css`, який підключає локальні українські шаблони переносів PrinceXML з `hyph-uk.pat`. Файл і його атрибуція походять із CTAN `hyph-utf8` (MIT); докладніше — у `src/kulish/styles/HYPH-UK-NOTICE.txt`. Інший CSS-файл можна вказати напряму:

```bash
poetry run kulish-render-html path/to/source.html --styles path/to/styles.css -o html/output.html
```

## Що налаштовувати

- `src/kulish/styles/styles.css` — формат сторінок, колонки, колонтитули, зноски та інші стилі верстки Куліша.
- `src/kulish/builder/config.py` — параметри розбору книг, назви та символи зносок.
- `src/kulish/builder/templates.py` — HTML-шаблони й JavaScript колонтитулів.
- `src/kulish/builder/renderer.py` — розбір вихідного HTML і побудова друкованої версії.
- `src/kulish/scripts/` — CLI-команди.
- `Makefile` — команди та шляхи джерела й результатів для Куліша.

## Формати друку Біблії Куліша

Підтримуються три незалежні профілі, кожен зі своїми HTML і PDF:

| Профіль | Розмір | Внутрішнє / зовнішнє поле | Верхнє / нижнє поле |
| --- | --- | --- | --- |
| `standard` | 110 × 180 мм | 10 / 8 мм | 13 / 8 мм |
| `1912` | 110 × 180 мм | 10 / 8 мм | 13 / 8 мм |
| `large` | 165 × 235 мм | 13 / 12 мм | 14 / 14 мм |
| `pocket-size` | 80 × 130 мм | 8 / 7 мм | 9 / 7 мм |

Для `pocket-size` поля — початкові значення, які можна змінити після пробного друку. Поля `large` відповідають заданим розмірам. Ліві та праві поля дзеркально змінюються на парних/непарних сторінках.

```bash
make kulish-render-pdf                 # стандартний 110x180
make kulish-render-large-html
make kulish-render-large-pdf           # pdf/kulish_bible_large.pdf
make kulish-render-pocket-html
make kulish-render-pocket-pdf          # pdf/kulish_bible_pocket.pdf
```

Використання іншого HTML-файлу джерела:

```bash
make kulish-render-large-pdf KULISH_SOURCE=sources/bible/another_kulish.html
make kulish-render-pocket-pdf KULISH_SOURCE=sources/bible/another_kulish.html
```

Джерело має зберігати структуру книг/розділів, яку підтримує наявний рендерер (наприклад, `section.book`, `.chapter`, `.verse`). Зміна джерела не змінює конфігурацію профілю.

Для ручного вибору формату через CLI:

```bash
poetry run kulish-render-html sources/bible/kulish_pulyuj_1905_corrected.html --profile large --output html/custom_large.html
```

**Централізовані налаштування** знаходяться в `src/kulish/builder/print_profiles.py`:
- `PROFILES`: розміри сторінки, внутрішні/зовнішні та верхні/нижні поля, базовий шрифт і міжрядковий інтервал;
- `BASE_STYLES`: спільні розміри заголовків, приміток, відступів, колонок, декоративного розмежовувача тощо;
- `overrides`: значення, які відрізняються для окремих профілів.

У `styles.css` значення підставляються через маркери на кшталт `{{page_width}}`, `{{body_font}}`, `{{column_gap}}` під час генерації HTML. Це забезпечує коректні розміри навіть усередині правил PrinceXML `@page`. Не передавайте файл CSS безпосередньо до PrinceXML без генерації HTML.

### Пагінація за виданням 1912 року

Профіль `1912` наближає розподіл тексту на сторінках до [віденського видання 1912 року](https://commons.wikimedia.org/wiki/File:Сьвяте_письмо_Старого_і_Нового_Завіту.pdf). Використовується той самий виправлений текст, що й у `standard`. Збіг кожного рядка та кожної сторінки не гарантовано.

```sh
make kulish-render-1912-html  # html/kulish_bible_1912.html
make kulish-render-1912-pdf   # pdf/kulish_bible_1912.pdf
```

Команда PDF також створює HTML. Обидві команди підтримують `KULISH_SOURCE`.
Для відтворення пробної верстки використовуйте Prince 17 і Gentium Book Plus.
У контрольній збірці текст Старого Завіту займає друковані сторінки 5–825, Нового — 3–249.
Номери у змісті відповідають друкованій нумерації кожного Завіту й відрізняються від порядкових номерів сторінок PDF.

Базовий кегль 7,5 пт та міжрядковий інтервал 1,07 задано в `src/kulish/builder/print_profiles.py`.
Нумерацію та відступи для окремих книг визначає `src/kulish/styles/pagination_1912.css`.

#### Надписи Псалтиря

Лише профіль `1912` відокремлює надписи від тексту псалмів. Перевірені межі зберігаються в `src/kulish/builder/psalm_headings.py`. Якщо початок або закінчення вірша в іншому джерелі відрізняється, текст залишається на місці.

- У 123 псалмах надпис виділяється з першого вірша. Буквиця відкриває основний текст.
- У Псалмі 60 вірші 1–2 оформлено як надпис зі збереженням нумерації джерела. Основний текст починається з вірша 3.
- У Псалмі 119 усі 22 назви строф стоять перед відповідними восьмивіршами. «Алеф.» узято з початку вірша 1, решту назв — із кінців попередніх строф.
- У 25 псалмах без надписів перший вірш починається одразу після номера псалма.
