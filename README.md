# API-калькулятор

Учебный проект: HTTP-сервис на Python 3.11 для выполнения арифметических операций.
Написан на FastAPI, входные данные проверяются через Pydantic, запускается через Uvicorn.
Проект собирается в Docker-образ, а GitHub Actions запускает тесты, статический анализ
Semgrep, аудит зависимостей pip-audit и сканирование Trivy.

## Что умеет

- Сложение, вычитание, умножение, деление и возведение в степень.
- Отдельные эндпоинты для каждой операции и общий `/evaluate`.
- `/evaluate` принимает только имя операции из списка, а не выражение, поэтому
  пользовательская строка не выполняется как код.
- Проверка операндов: принимаются только конечные числа, строки и булевы значения
  отклоняются, лишние поля запрещены.
- Ошибки валидации возвращаются с кодом 422, деление на ноль и недопустимый
  результат вычисления — с кодом 400.
- Служебные эндпоинты `/health` и `/version`, документация `/docs` и схема `/openapi.json`.
- Контейнер работает от пользователя `10001:10001`.

## Эндпоинты

| Метод | Путь | Назначение |
|---|---|---|
| POST | `/add`, `/subtract`, `/multiply`, `/divide`, `/power` | Операция над числами `a` и `b` |
| POST | `/evaluate` | Операция из поля `operation`: `add`, `subtract`, `multiply`, `divide`, `power` |
| GET | `/health` | Проверка состояния, ответ `{"status":"ok"}` |
| GET | `/version` | Текущая версия приложения |
| GET | `/docs` | Swagger UI |
| GET | `/openapi.json` | Схема OpenAPI |

## Структура проекта

```text
.
├── .github/workflows/ci-cd.yml  # тесты, сборка, проверки и тег версии
├── app/
│   ├── __init__.py
│   └── main.py                  # FastAPI-приложение
├── labs/
│   └── weak_fingerprint.py      # учебный пример для Semgrep (CWE-327)
├── tests/
│   └── test_main.py
├── docs/
│   ├── Отчет_анализ_уязвимостей_API_калькулятор.docx
│   ├── ANALYSIS.md              # разбор результатов и выбор базового образа
│   ├── CHEATSHEET.md            # краткие ответы на вопросы к защите
│   ├── SECURITY_REPORT.md       # отчёт по проверкам безопасности
│   └── Исходные_JSON_отчеты_сканеров.zip
├── .dockerignore
├── .gitignore
├── .semgrep.yml
├── Dockerfile
├── README.md
├── requirements-dev.txt
├── requirements.txt
└── VERSION
```

Исходные JSON-отчёты Semgrep, pip-audit и Trivy собраны в
[`docs/Исходные_JSON_отчеты_сканеров.zip`](docs/Исходные_JSON_отчеты_сканеров.zip).
В архиве также есть `manifest.json` с контрольными суммами и областью сканирования.
Итоги проверок описаны в [docs/SECURITY_REPORT.md](docs/SECURITY_REPORT.md).

## Запуск локально

Нужен Python 3.11.

```bash
python3.11 -m venv .venv
source .venv/bin/activate          # Linux/macOS
# .\.venv\Scripts\Activate.ps1     # Windows PowerShell
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
```

Запуск сервера:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

После запуска документация доступна по адресу `http://127.0.0.1:8000/docs`.
Примеры запросов:

```bash
curl -X POST http://127.0.0.1:8000/add \
  -H "Content-Type: application/json" \
  -d '{"a": 7, "b": 5}'

curl -X POST http://127.0.0.1:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{"operation": "power", "a": 2, "b": 8}'
```

Ответы: `{"result":12.0}` и `{"result":256.0}`. При делении на ноль сервер вернёт
`400` и `{"detail":"Division by zero"}`, а при неизвестной операции — `422`.

Версию можно переопределить переменной `APP_VERSION`:

```bash
APP_VERSION=2.4.1 python -m uvicorn app.main:app --port 8000
```

В PowerShell: `$env:APP_VERSION = '2.4.1'` перед запуском Uvicorn.

## Сборка и запуск в Docker

```bash
docker build --pull --no-cache --build-arg APP_VERSION=0.1.0 -t calculator:0.1.0 .
docker run --detach --name calculator \
  --env APP_VERSION=0.1.0 \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m \
  --cap-drop ALL --security-opt no-new-privileges \
  -p 8000:8000 calculator:0.1.0
```

В Windows PowerShell длинную команду `docker run` нужно записать в одну строку.
Проверка:

```bash
docker inspect calculator --format '{{.State.Health.Status}} {{.Config.User}}'
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/version
```

Остановка и удаление контейнера:

```bash
docker rm -f calculator
```

Образ основан на официальном `python:3.11-alpine`, закреплённом по digest. При сборке
обновляются пакеты Alpine, устанавливаются зависимости из `requirements.txt`,
выполняется `pip check`, после чего `pip`, `setuptools` и `wheel` удаляются.

## CI/CD

Workflow `.github/workflows/ci-cd.yml` запускается при push в `main`.

1. Запускает `pytest` и `pip check` на Python 3.11.
2. Вычисляет версию: к patch-части `VERSION` прибавляется `github.run_number`.
   Например, при `VERSION=0.1.0` и запуске № 12 получается `0.1.12`. Файл `VERSION`
   в репозитории не изменяется, версия передаётся в образ через `APP_VERSION`.
3. Собирает образ без кэша и проверяет его: пользователя `10001`, версию, работу
   read-only контейнера и HTTP-эндпоинты.
4. Запускает Semgrep для `app/` (блокирует сборку при находках) и отдельно для `labs/`
   (находка попадает в отчёт, но не блокирует сборку). Затем запускает pip-audit и Trivy:
   проверку Dockerfile, зависимостей и собранного образа.
5. Сохраняет артефакты `security-<версия>-<попытка>` и `calculator-image-<версия>-<попытка>`.
6. Если все проверки прошли, создаёт аннотированный тег `v<версия>` на текущем коммите.

Для публикации тега job `tag` использует `contents: write`. Если в настройках
репозитория Actions ограничены правами только на чтение, разрешите запись
в **Settings → Actions → General → Workflow permissions**.

## Документация

- [docs/SECURITY_REPORT.md](docs/SECURITY_REPORT.md) — итоги проверок безопасности.
- [docs/Отчет_анализ_уязвимостей_API_калькулятор.docx](docs/Отчет_анализ_уязвимостей_API_калькулятор.docx) — исправленный отчёт в формате Word.
- [docs/Исходные_JSON_отчеты_сканеров.zip](docs/Исходные_JSON_отчеты_сканеров.zip) — исходные JSON-отчёты сканеров.
- [docs/ANALYSIS.md](docs/ANALYSIS.md) — разбор находок и выбор базового образа.
- [docs/CHEATSHEET.md](docs/CHEATSHEET.md) — короткие ответы на вопросы к защите.

## Локальные проверки

Если установлены Semgrep, pip-audit и Trivy, команды можно повторить локально:

```bash
mkdir -p reports
semgrep scan --config .semgrep.yml --metrics off --disable-version-check --strict --error \
  --json-output=reports/semgrep-app.json app
semgrep scan --config .semgrep.yml --metrics off --disable-version-check --strict \
  --json-output=reports/semgrep-lab.json labs
pip-audit --strict --disable-pip --no-deps \
  --requirement requirements.txt --format json --output reports/pip-audit.json
trivy config --severity HIGH,CRITICAL --format json --output reports/trivy-config.json .
trivy fs --scanners vuln --format json --output reports/trivy-fs.json .
```

Каталог `reports/` исключён из Git и Docker build context. Для сканирования образа
используется сохранённый архив:

```bash
docker save -o reports/calculator-0.1.0.tar calculator:0.1.0
trivy image --input reports/calculator-0.1.0.tar --scanners vuln \
  --severity HIGH,CRITICAL --format json --output reports/trivy-image.json
```

## Ограничения

Сервис предназначен для учебной демонстрации. В нём нет аутентификации,
ограничения частоты запросов и TLS. Для размещения во внешней сети нужен обратный
прокси с HTTPS и проверкой доступа. При обновлении зависимостей или базового образа
образ нужно пересобрать и просканировать заново.
