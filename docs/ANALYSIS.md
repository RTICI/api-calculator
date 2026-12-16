# Разбор результатов проверки безопасности

Здесь собраны пояснения к отчётам, которые лежат в `docs/SECURITY_JSON_REPORTS.zip`.
Сканирование выполнялось 16 декабря 2026 года для локальной сборки
`calculator:0.1.0` (Linux amd64, Python 3.11, Alpine 3.25.1). Версии инструментов:
Semgrep 1.189.0, pip-audit 2.10.1, Trivy 0.77.0.

## Краткие итоги

| Проверка | Результат |
|---|---|
| Semgrep, `app/` | 0 находок |
| Semgrep, `labs/` | 1 предупреждение CWE-327 в `labs/weak_fingerprint.py:9` |
| pip-audit, `requirements.txt` | 15 пакетов, 0 уязвимостей |
| Trivy config, Dockerfile | 20 проверок пройдено, 0 ошибок |
| Trivy fs, `requirements.txt` | 0 записей с CVE |
| Trivy image, `calculator:0.1.0` | 0 записей с CVE в Alpine и Python-пакетах |

В Docker-образе нет `pip`, `setuptools` и `wheel`: они удаляются при сборке. В приложении
нет вызовов `eval()`, а зависимости зафиксированы точными версиями.

## Почему пустые записи Trivy — не уязвимости

В JSON-отчётах Trivy для Alpine в массивах `Vulnerabilities` встречаются элементы `{}`.
У них нет полей `VulnerabilityID`, `PkgName`, `InstalledVersion` и `Severity`. Это
служебные пустые записи, а не найденные CVE. При подсчёте учитываются только объекты
с непустым `VulnerabilityID`; таких в `trivy-image.json` и `trivy-fs.json` нет.

## Почему выбран Alpine

Первый образ собирался на `python:3.11-slim-bookworm` (Debian 12.15). По исторической
записи проекта тот скан дал 2 CRITICAL и 89 HIGH, среди них CVE-2025-7458 в системной
SQLite и CVE-2023-45853 в zlib. Исходный JSON того запуска не сохранился, поэтому
в архив он не включён.

Затем отдельно проверялись два базовых образа-кандидата:

- `python:3.11-slim-trixie` (Debian 13.8) — 60 записей в системных пакетах,
  18 уникальных CVE уровня HIGH, плюс две находки в Python-пакетах;
- `python:3.11-alpine` (Alpine 3.25.1) — системных CVE нет, но остаются те же две
  находки в Python-пакетах.

Обе находки в Python-пакетах — это `jaraco.context 5.3.0` (CVE-2026-23949) и
`wheel 0.45.1` (CVE-2026-24049). Они относятся к установочной среде базового образа.
В итоговом Dockerfile пакеты Alpine обновляются, а `pip`, `setuptools` и `wheel`
удаляются, поэтому в финальном образе этих уязвимостей уже нет.

## Учебный пример CWE-327

`labs/weak_fingerprint.py` вычисляет MD5 от фиксированной строки. Это нужно, чтобы
показать работу собственного правила Semgrep `calculator-python-md5`. Файл не входит
в `app/` и не попадает в Docker-образ. Если понадобится хеш, стойкий к коллизиям,
нужно заменить MD5 на SHA-256:

```python
import hashlib

sample = b"public calculator lab sample"
fingerprint = hashlib.sha256(sample).hexdigest()
```

После замены правило `calculator-python-md5` перестанет срабатывать на этот файл.

## Защита от динамического выполнения кода

В `.semgrep.yml` есть второе правило — `calculator-python-dynamic-eval` (CWE-95).
Оно ищет вызов `eval()`. В приложении такого вызова нет: модель `EvaluationRequest`
принимает `operation` как `Literal` с пятью допустимыми значениями, а `/evaluate`
вызывает нужную функцию из словаря `OPERATIONS`. Строка вроде `"2 + 2"` не проходит
валидацию и возвращает 422.

## Как проверить, что отчёт относится к нужному образу

В CI Trivy сканирует архив, полученный командой `docker save`. Перед этим workflow
считает SHA-256 файла конфигурации из архива и сравнивает его с полем
`Metadata.ImageID` в `trivy-image.json`. Если они не совпадают, job завершается
с ошибкой. Это защищает от ситуации, когда тег образа уже указывает на другую сборку.

## Файлы в архиве

- `semgrep-app.json`, `semgrep-lab.json` — результаты Semgrep.
- `pip-audit.json` — аудит 15 зависимостей из `requirements.txt`.
- `trivy-config.json`, `trivy-fs.json`, `trivy-image.json` — проверки итогового проекта.
- `trivy-alpine-base.json`, `trivy-python-base.json` — проверки образов-кандидатов.
- `manifest.json` — версии инструментов, SHA-256 файлов и примечания к области сканирования.
