<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:000000,100:E50914&height=180&section=header&text=HushHush&fontSize=60&fontColor=fff&animation=twinkling&fontAlignY=35&desc=Портативный%20менеджер%20паролей&descAlignY=60&descSize=18" width="100%"/>

<a href="https://git.io/typing-svg">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&pause=1000&color=E50914&center=true&vCenter=true&width=600&lines=Python+%7C+PySide6+%7C+cryptography;Fernet+AES+%2B+PBKDF2+480k;%D0%9E%D0%B4%D0%B8%D0%BD+exe+%D0%BD%D0%B0+%D0%B2%D0%BD%D0%B5%D1%88%D0%BD%D0%B5%D0%BC+HDD;%D0%AD%D0%BA%D1%81%D0%BF%D0%BE%D1%80%D1%82+%2F+%D0%B8%D0%BC%D0%BF%D0%BE%D1%80%D1%82+.hush;%D0%9F%D0%BE%D1%80%D1%8F%D0%B4%D0%BE%D0%BA+%D1%81%D1%82%D1%80%D0%B5%D0%BB%D0%BA%D0%B0%D0%BC%D0%B8" alt="Typing SVG" />
</a>

<br/>

<img src="https://komarev.com/ghpvc/?username=EvgenySkorik&label=HushHush%20VIEWS&color=E50914&style=flat-square&base=20" alt="HushHush views" />

</div>

Портативный менеджер паролей для Windows. Один `.exe` на внешнем HDD — вставил в любой компьютер, открыл, работаешь. Данные шифруются мастер-паролем и лежат рядом с программой.

---
## <img src="images/lock-key.png" width="35" align="absmiddle" /> Возможности

- **Портативность**: вся программа — один `HushHush.exe`. База (`data.db`) и соль (`salt.bin`) создаются рядом с exe, никаких следов в `AppData` или реестре.
- **Шифрование**: база на диске всегда зашифрована (Fernet/AES + PBKDF2, 480 000 итераций). Без мастер-пароля данные не прочитать.
- **Автосохранение**: каждое изменение (добавление, правка ячейки, удаление) сразу пишется на диск.
- **Атомарная запись**: краш или отключение питания не повредят базу — старый `data.db` остаётся целым.
- **Бэкап**: при каждом сохранении предыдущая версия копируется в `data.db.bak`.
- **Поиск**: фильтрация по всем колонкам на лету.
- **Редактирование на месте**: двойной клик по ячейке — правишь прямо в таблице.
- **Удаление по `Delete`**: выделил строку — нажал `Delete`.
- **Порядок записей**: кнопки «Вверх» / «Вниз» (и `Ctrl+↑` / `Ctrl+↓`) переставляют выделенную строку. Работает и при активном поиске.
- **Экспорт / импорт `.hush`**: зашифрованный файл для переноса базы или восстановления после обновления. Импорт спрашивает пароль от файла, предлагает «Заменить текущие» или «Добавить к текущим» (дубликаты по `service` + `login` пропускаются).
- **Мнемонические фразы**: поле «Пароль» — многострочное, можно хранить фразу из 12/24 слов. В таблице длинный пароль сокращается до 40 символов, полная фраза — при двойном клике.
- **Генератор пароля**: кнопка «Сгенерировать» в диалоге записи — 16 символов, буквы + цифры + спецсимволы.
- **Пароли видны открыто**: доступ уже защищён мастер-паролем.

---

## <img src="images/requirement.png" width="35" align="absmiddle" /> Требования

### Для запуска (конечный пользователь)
- Windows 10/11 (x64).
- Ничего устанавливать не нужно — только `HushHush.exe`.

### Для сборки (разработчик)
- **Windows-версия Python** (например, `C:\Python\Python311`).
- Зависимости в Windows-питоне: `PySide6`, `cryptography`, `pyinstaller`.

> Собирать должен **Windows-питон**. Из WSL это `python.exe`, из PowerShell/CMD — `python`. Результат одинаковый.

---
## Сброс МАСТЕР-ПАРОЛЯ
- Восстановить его невозможно — это фундаментальное свойство шифрования, а не баг. Бэкдоров нет.

 - Единственный выход — начать заново: удалить data.db, data.db.bak и salt.bin из папки с программой. 
 - Все записи будут потеряны безвозвратно — программа создаст новую пустую базу при следующем запуске. Это не «сброс пароля», а именно удаление данных.

---

## <img src="images/rocket.png" width="35" align="absmiddle" /> Сборка `.exe`

Все команды ниже выполняются **Windows-питоном**. Из WSL это `python.exe`, из PowerShell/CMD — `python`.

### 1. Установить зависимости в Windows-питон

```bash
python.exe -m pip install PySide6 cryptography pyinstaller
```

### 2. Очистить старый кэш

```bash
python.exe -m pip install PySide6 cryptography pyinstaller
```

### 3. Собрать

```bash
python.exe -m PyInstaller --onefile --windowed --name HushHush --clean src/jenpass/main.py
```

### Структура проекта
```text
HushHush/
├── src/
│   └── jenpass/
│       ├── __init__.py
│       ├── crypto.py      # шифрование (Fernet + PBKDF2)
│       ├── main.py        # запуск, диалог мастер-пароля
│       ├── storage.py     # чтение/запись, атомарность, бэкап, экспорт/импорт
│       └── ui.py          # главное окно (PySide6)
├── tests/
│   ├── __init__.py
│   ├── test_crypto.py
│   └── test_storage.py
├── pyproject.toml
├── uv.lock
└── README.md
```

### Файлы на HDD (после первого запуска)
```text
Passwords/
├── HushHush.exe      # программа
├── data.db           # зашифрованная база (создаётся сама)
├── salt.bin          # соль для ключа (создаётся сама)
└── data.db.bak       # бэкап предыдущей версии (появляется после 2-го сохранения)
└── .hush             # зашифрован, открытых данных внутри нет, для Экспорта/Импорта (появляется после действия)
```