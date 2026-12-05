# Заяви на державну реєстрацію ЛЗ (dec.gov.ua)

[![CI](https://github.com/rad4949/teva-test-task/actions/workflows/ci.yml/badge.svg)](https://github.com/rad4949/teva-test-task/actions/workflows/ci.yml)

Скрипт збирає тижневі переліки заяв на державну реєстрацію лікарських засобів
з сайту ДЕЦ МОЗ України за останні 6 місяців і формує PDF-звіт: статистика, діаграми
та повний перелік заяв. Умова завдання — у [TASK.md](TASK.md).

## Запуск

Потрібен Python 3.10+.

**Windows:**

```
run.bat
```

**Linux / macOS:**

```bash
./run.sh
```

Скрипт сам створить віртуальне середовище, встановить залежності, сформує звіт і відкриє його.

**Вручну:**

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

**Docker** (Python не потрібен):

```bash
docker build -t dec-report .
docker run --rm -v "$(pwd)/output:/app/output" dec-report
```

У Windows PowerShell: `-v "${PWD}/output:/app/output"`.

## Результат

У папці `output/`:

- `report.pdf` — звіт;
- `applications.csv` — об'єднаний перелік заяв;
- `charts/` — діаграми.

## Параметри

```bash
python main.py --months 3                  # інший період (за замовчуванням 6 міс.)
python main.py --include-reregistration    # додати заяви на перереєстрацію
python main.py --no-cache                  # завантажити файли заново
python main.py --help
```

Ті самі параметри працюють з `run.bat`, `run.sh` і `docker run`.

## Як це працює

1. Через відкритий API сайту (WordPress REST API) отримується список тижневих публікацій.
2. З кожної публікації завантажується DOCX-файл з таблицею заяв.
3. Таблиці об'єднуються, дублікати видаляються, рядки сортуються від нових до старих.
4. Рахуються: загальна кількість заяв, розрізи за заявниками та МНН, динаміка за тижнями.
5. Будуються діаграми та формується PDF.

Код — у папці [dec_report/](dec_report/), точка входу — [main.py](main.py).

## Тести

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

Тести не звертаються до сайту — його відповіді імітуються. На GitHub тести та лінтер
запускаються автоматично. PDF-звіт також можна сформувати без локального запуску:
**Actions → Generate PDF report → Run workflow**, файл буде в розділі **Artifacts**.
