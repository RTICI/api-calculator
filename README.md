# Calculator API: CI/CD, версии и DevSecOps

Учебный проект API-калькулятора на **Python 3.11, FastAPI, Pydantic и Uvicorn**. GitHub Actions запускает тесты, вычисляет уникальную patch-версию, собирает и проверяет Docker-образ, сохраняет JSON-отчёты и после успешных проверок публикует аннотированный Git-тег.

## Что реализовано

- Пять арифметических операций: сложение, вычитание, умножение, деление и возведение в степень.
- `POST /evaluate` принимает имя операции из фиксированного списка. Сервер не интерпретирует пользовательские строки как исходный код.
- `GET /health`, `GET /version`, интерактивная документация `/docs` и схема OpenAPI `/openapi.json`.
- Pydantic проверяет операнды как конечные числа, не преобразует строки и запрещает незадекларированные поля. Ошибки входных данных имеют статус **422**, ошибки вычислений и деление на ноль — **400**.
- Runtime-зависимости приложения зафиксированы в `requirements.txt`. Тестовые зависимости `httpx2` и `pytest` находятся отдельно в `requirements-dev.txt`; их нет в production-образе. В контейнер копируются только файлы, нужные для работы приложения.
- Образ основан на закреплённом по digest официальном `python:3.11-alpine`; сборка обновляет Alpine packages, устанавливает только pinned runtime-зависимости, удаляет `pip`, `setuptools`, `wheel` и запускает приложение от UID/GID `10001`.

## Структура проекта

```text
.
├── .github/workflows/ci-cd.yml  # тесты, сборка, проверки, отчёты и Git-тег
├── .dockerignore
├── .gitignore
├── .semgrep.yml                 # учебные правила CWE-327 и CWE-95
├── ANALYSIS.md                  # проверяемые результаты и план исправления
├── .docs/                       # отчёт по безопасности и исходные JSON сканеров
│   ├── SECURITY_REPORT.md
│   └── SECURITY_JSON_REPORTS.zip
├── CHEATSHEET.md                # короткие ответы на вопросы защиты
├── app/
│   ├── __init__.py
│   └── main.py                  # FastAPI-приложение
├── labs/
│   └── weak_fingerprint.py      # безопасный учебный пример для SAST
├── tests/
│   └── test_main.py
├── Dockerfile
├── README.md
├── requirements-dev.txt
├── requirements.txt
└── VERSION
```

## Запуск локально

Нужен **Python 3.11** и доступ к PyPI. Для Windows, macOS и Linux команды одинаковы, если команда `python` запускает Python 3.11.

### Установить зависимости и запустить тесты

**Windows PowerShell:**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
```

**Linux/macOS:**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
```

### Запустить HTTP API

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Откройте `http://127.0.0.1:8000/docs`. Пример запроса из PowerShell или bash:

```bash
curl -X POST http://127.0.0.1:8000/add \
  -H "Content-Type: application/json" \
  -d '{"a": 7, "b": 5}'
```

Ответ: `{"result":12.0}`.

```bash
curl -X POST http://127.0.0.1:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{"operation":"power", "a":2, "b":8}'
```

Ответ: `{"result":256.0}`. Если отправить деление на ноль, сервер вернёт HTTP `400` и `{"detail":"Division by zero"}`. Если отправить выражение вместо разрешённого имени операции, вернётся HTTP `422`.

`APP_VERSION` переопределяет значение из корневого файла `VERSION`:

```bash
APP_VERSION=2.4.1 python -m uvicorn app.main:app --port 8000
```

В PowerShell: `$env:APP_VERSION = '2.4.1'`; затем запустите Uvicorn. `/version` и OpenAPI будут показывать `2.4.1`.

## Сборка и запуск Docker

Нужны установленные Docker Engine и Docker CLI.

```bash
docker build --pull --no-cache --build-arg APP_VERSION=0.1.0 -t calculator:0.1.0 .
docker run --detach --name calculator \
  --env APP_VERSION=0.1.0 \
  --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m \
  --cap-drop ALL --security-opt no-new-privileges \
  -p 8000:8000 calculator:0.1.0
```

В Windows PowerShell у команды `docker run` перенесите параметры на одну строку или замените символы `\` в конце строк на обратные апострофы `` ` ``.

Проверьте контейнер и API:

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/version
http://127.0.0.1:8000/docs
```

Ожидаемые ответы `/health` и `/version`:

```json
{"status":"ok"}
```

```json
{"version":"0.1.0"}
```

Получить состояние и пользователя контейнера:

```bash
docker inspect calculator --format '{{.State.Health.Status}} {{.Config.User}}'
```

Остановить и удалить контейнер:

```bash
docker rm -f calculator
```

## Работа GitHub Actions

Workflow `.github/workflows/ci-cd.yml` запускается при `push` в ветку `main`. Репозиторий должен разрешать GitHub Actions запись в содержимое репозитория для заключительной публикации Git-тега.

1. Создаёт среду Python 3.11, устанавливает зафиксированные test/runtime-зависимости и запускает `pytest`.
2. Проверяет формат базовой версии в `VERSION` и к базовой patch-версии прибавляет `github.run_number`. Например, для `VERSION=0.1.0` запуск № 12 создаст `0.1.12`, следующий запуск № 13 — `0.1.13`. При повышении базовой версии в `VERSION` новый patch вычисляется относительно её значения. Повторный запуск workflow с тем же номером версии не увеличивает его: GitHub сохраняет `run_number` между попытками.
3. Пересобирает контейнер с `--pull --no-cache` и `APP_VERSION` как build argument, чтобы применить Alpine security updates и поместить правильную версию в image metadata. После `pip check` установщик Python удаляется. Smoke-test проверяет UID `10001`, APP_VERSION, read-only root filesystem и API.
4. Запускает Semgrep на коде API (проверка блокирует сборку) и отдельно на учебном SAST-примере (находка фиксируется в отчёте, но **не** блокирует сборку).
5. Проверяет зависимости приложения командой pip-audit. Отдельные запуски Trivy сохраняют результаты проверки настроек Dockerfile, зависимостей и уже собранного образа. В CI `--exit-code 1` блокирует release/tag при HIGH/CRITICAL находках.
6. При успехе всех обязательных проверок создаёт и публикует аннотированный тег `v<версия>` на исходном commit. Job проверяет, не занят ли тег другим commit. GitHub Actions сам не запускает workflows, используя выданный для job `GITHUB_TOKEN`, а workflow дополнительно ограничен push в `main` и пропускает коммиты с `[skip ci]`. Тегирование не создаёт commit и не запускает workflow повторно. Код `VERSION` при каждом запуске коммитить не нужно: вычисленная версия попадает в приложение через переменную `APP_VERSION`.

Проверки Trivy и Semgrep в приложении завершают job с ошибкой при HIGH/CRITICAL проблемах. pip-audit возвращает ошибку при известных уязвимостях. Учебное SAST-предупреждение `CWE-327` в `labs/` намеренно остаётся только в отчёте. Поэтому проблемный пример не используется приложением, не попадает в Docker-образ и не блокирует учебный релиз. Если блокирующая проверка обнаружит проблему, публикация тега не произойдёт. Trivy также проверяет Dockerfile; CI независимо проверяет UID действительно запущенного образа.

GitHub Actions сохраняет артефакты вида:

- `security-<версия>-<попытка>` — JSON-отчёты `semgrep-app.json`, `semgrep-lab.json`, `pip-audit.json`, `trivy-config.json`, `trivy-fs.json`, `trivy-image.json` и `build.txt`. Артефакт прикрепляется даже при неудаче сканирования.
- `calculator-image-<версия>-<попытка>` — архив уже просканированного Docker-образа для скачивания.

Артефакты можно скачать в **GitHub → Actions → нужный запуск → Artifacts**. Срок хранения — 30 дней. Итоговые теги доступны в **GitHub → Releases → Tags**.

Локальная папка `reports/` содержит архив и отчёты проверенного здесь образа. Не добавляйте архивы в публичный Git: `reports/` исключён из `.gitignore` и Docker build context.

Краткие ответы на экзаменационные вопросы собраны в [CHEATSHEET.md](CHEATSHEET.md); подробный разбор CVE, CWE и плана исправления — в [ANALYSIS.md](ANALYSIS.md).

Отчёт о находках находится в [`.docs/SECURITY_REPORT.md`](.docs/SECURITY_REPORT.md). Оригинальные JSON-отчёты Semgrep, pip-audit и Trivy собраны отдельно в [`.docs/SECURITY_JSON_REPORTS.zip`](.docs/SECURITY_JSON_REPORTS.zip); это локальный скан `calculator:0.1.0`. JSON последнего CI для версии `0.1.7` можно скачать из [Actions run #7 → Artifacts](https://github.com/RTICI/api-calculator/actions/runs/49853100778), артефакт `security-0.1.7-1`.

## Публикация работы в публичном GitHub-репозитории

1. На GitHub создайте новый репозиторий с видимостью **Public**. При создании не добавляйте GitHub README, лицензию или `.gitignore`, поскольку эти файлы уже подготовлены в проекте.
2. В терминале из корня этого проекта инициализируйте ветку `main`, зафиксируйте работу и добавьте URL созданного репозитория:

   ```bash
   git init --initial-branch=main
   git add .
   git commit -m "Build secure calculator API and CI/CD pipeline"
   git remote add origin https://github.com/ВАШ-АККАУНТ/ВАШ-РЕПОЗИТОРИЙ.git
   git push --set-upstream origin main
   ```

    Для старой версии Git без параметра `--initial-branch` используйте `git init`, затем `git branch -M main` перед первым push.
3. В настройках GitHub откройте **Settings → Actions → General → Workflow permissions** и разрешите workflow доступ на запись к содержимому репозитория, чтобы job смог опубликовать тег версии.
4. После push откройте **Actions** и дождитесь завершения `Calculator CI/CD`. При успешных проверках появится аннотированный тег `v<версия>`; скачайте security artifacts и приложите ссылку на публичный репозиторий к сдаче работы.

Локальная папка `reports/` содержит JSON-отчёты и проверенный Docker archive. Она исключена из Git и Docker build context. GitHub Actions отдельно сохраняет отчёты соответствующего запуска как workflow artifacts.

## Сканы и намеренный пример для этапа 4

Локальные команды в Bash при установленном Semgrep и pip-audit:

```bash
mkdir -p reports
semgrep scan --no-git-ignore --config .semgrep.yml --metrics off \
  --disable-version-check --strict --json-output=reports/semgrep-lab.json labs
semgrep scan --no-git-ignore --config .semgrep.yml --metrics off \
  --disable-version-check --strict --error --json-output=reports/semgrep-app.json app
pip-audit --strict --disable-pip --no-deps \
  --requirement requirements.txt --format json --output reports/pip-audit.json
trivy fs --scanners vuln --format json \
  --output reports/trivy-fs.json .
trivy config --severity HIGH,CRITICAL --exit-code 1 --format json \
  --output reports/trivy-config.json .
```

Trivy сканирует локально собранный образ и его системные и Python-пакеты. JSON-отчёт сохраняется в `reports/trivy-image.json`. Каталог `reports/` — результат локальной проверки; он исключён из Git и Docker build context. Итоговый финальный image scan сохранён отдельно после последней пересборки.

Учебный `labs/weak_fingerprint.py` вычисляет MD5-хеш фиксированной **публичной** строки. Собственное правило Semgrep находит этот алгоритм и помещает в JSON отчёта finding `calculator-python-md5` с **CWE-327**. Сравните результат с исправлением: замените в отдельной копии файла вызов `hashlib.md5` на `hashlib.sha256`; правило больше не должно срабатывать. MD5 в примере не используется для паролей, проверки подлинности или защиты файлов.

Второе правило `calculator-python-dynamic-eval` с **CWE-95** автоматически сигнализирует, если в Python-код приложения кто-нибудь добавит вызов `eval(...)`. В коде проекта `eval()` намеренно отсутствует: `/evaluate` использует allowlist `OPERATIONS` и принимает только имена операций из `Literal`. Строка вроде `2 + 2` **не** является разрешённой операцией и отклоняется валидацией. Так опасная конструкция ловится статическим анализом, а пользовательский ввод при этом никогда не исполняется.

## Ограничения демонстрационной системы

Приложение предназначено для лабораторной защиты. Оно не включает аутентификацию, ограничение частоты запросов, TLS-терминацию или публикацию образа в реестре. Для внешнего размещения защитите API обратным прокси и аутентификацией. Обновляйте закреплённые версии Python, библиотек, Docker-базового образа и инструментов анализа в ревьюваемом изменении.
