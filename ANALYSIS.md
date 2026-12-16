# Анализ безопасности: локальные результаты финального проекта

Все приведённые ниже фактические результаты получены 16 декабря 2026 на проверенных файлах проекта. Docker image: `calculator:0.1.0`, linux/amd64, официальный Python 3.11 Alpine 3.25.1, runtime UID/GID `10001:10001`. Полные machine-readable evidence-файлы находятся в `reports/`.

## Итоги инструментальных проверок

| Инструмент | Фактический результат |
|---|---|
| Semgrep 1.189.0, `app/` | 0 findings; приложение прошло blocking scan. |
| Semgrep 1.189.0, `labs/` | 1 намеренный warning `calculator-python-md5`, CWE-327, `labs/weak_fingerprint.py:9`. |
| pip-audit 2.10.1, 15 production pins | 0 известных на момент проверки CVE/advisories. |
| Trivy 0.77.0, Dockerfile config, повторный scan 16.12.2026 12:34:58 UTC | 20 successful checks, 0 failed checks; HIGH/CRITICAL misconfiguration нет. Отчёт: `reports/trivy-config.json`. |
| Trivy 0.77.0, source filesystem, повторный scan 16.12.2026 12:35:30 UTC | Проверено 15 production Python pins из `requirements.txt`; записей с CVE ID — 0, HIGH — 0, CRITICAL — 0. Отчёт: `reports/trivy-fs.json`. |
| Trivy 0.77.0, final image, ОС Alpine 3.25.1 | Проверено 38 системных пакетов; записей с CVE ID — 0, HIGH — 0, CRITICAL — 0. |
| Trivy 0.77.0, final image, Python | Проверено 15 runtime-пакетов; записей с CVE ID — 0, HIGH — 0, CRITICAL — 0. |
| Docker smoke/integration | Все арифметические endpoint и `/evaluate` успешны; `/divide` при нулевом знаменателе возвращает 400; неправильное значение — 422. `/docs` и health/version работают. Контейнер: UID 10001, read-only rootfs, `CapDrop=ALL`, `no-new-privileges`, healthcheck `healthy`. |
| Остальные проверки | `pytest`: 20 passed; `pip check`: успешно; `actionlint`: успешно. |

### Пустые vulnerability placeholders в Trivy JSON

Для Alpine в Trivy JSON 0.77.0 присутствуют пустые записи `{}` в двух массивах `Vulnerabilities`: одна для OS target и одна для Python target. В них нет `VulnerabilityID`, package name, installed version и severity. Это не CVE. В приведённых выше итогах CVE учитываются только записи с реальным непустым `VulnerabilityID`; таких записей в финальном отчёте нет. Проверка Trivy завершилась успешно.

Trivy Docker image archive подтверждён по точному config digest: archive config ID `sha256:55d1e8eb8dbd2a260690a06f6f03d9f4f2a53ec91e73478e6b77b835f35f7688` равен `Metadata.ImageID` файла `reports/trivy-image.json`. Скан выполнен 16 декабря 2026 в `12:31:55 UTC` на `calculator:0.1.0`, `linux/amd64`. Docker Desktop image/index ID — `sha256:ed3244d175a8d9001c36d5569b4541d7e1f96908efa7321d48cf12e0e73f5680`. Эти ID отражают разные представления одной сборки; report сравнивается с config digest из TAR, а не с manifest-list ID.

## Намеренный CWE-327: демонстрация Semgrep

`labs/weak_fingerprint.py` вычисляет MD5 фиксированной публичной строки. Значение не используется API и не защищает данные или пароли. Собственное правило `.semgrep.yml` обнаруживает вызов как CWE-327. Это намеренная демонстрация SAST; файл исключён из production Docker image, а соответствующий lab scan не блокирует CI.

Исправление примера при необходимости криптографической стойкости к коллизиям:

```python
import hashlib

sample = b"public calculator lab sample"
fingerprint = hashlib.sha256(sample).hexdigest()
```

После исправления rule `calculator-python-md5` перестаёт совпадать.

## CWE-95: динамическое выполнение кода

В приложении нет уязвимого `eval()`. Правило Semgrep `calculator-python-dynamic-eval` с CWE-95 служит guardrail: оно найдёт такой вызов, если его добавят позднее. `/evaluate` безопасно принимает `Literal` из фиксированного перечня операций и вызывает функцию из `OPERATIONS`. Пользовательская строка `"2 + 2"` отклоняется HTTP 422.

Эскиз безопасного решения:

```python
from typing import Literal

from pydantic import BaseModel, ConfigDict


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: Literal["add", "subtract", "multiply", "divide", "power"]
    a: float
    b: float


OPERATIONS = {
    "add": lambda request: request.a + request.b,
    "subtract": lambda request: request.a - request.b,
    "multiply": lambda request: request.a * request.b,
    "divide": lambda request: request.a / request.b,
    "power": lambda request: request.a**request.b,
}


def calculate(request: EvaluationRequest) -> float:
    return OPERATIONS[request.operation](request)
```

Фактический production-код в `app/main.py` дополнительно проверяет конечность чисел, деление на ноль и ограничения вещественного `math.pow`.

## Исторический отчёт и выбор base image

Первый image на официальном `python:3.11-slim-bookworm` (Debian 12.15) получил 2 CRITICAL и 89 HIGH findings, включая:

- `CVE-2025-7458` — CRITICAL для системной SQLite 3.40.1;
- `CVE-2023-45853` — CRITICAL для системной zlib 1.2.13;
- `CVE-2026-23949` и `CVE-2026-24049` — HIGH в vendored `jaraco.context` и `wheel` внутри base `setuptools`.

После проверки альтернатив выбран официальный `python:3.11-alpine` по закреплённому digest. Финальный Dockerfile обновляет пакеты Alpine, устанавливает ровно pinned runtime-зависимости, проверяет их через `pip check`, удаляет `pip`, `setuptools`, `wheel` и переводит процесс на UID 10001. Конечный scan не показывает CVE с идентификатором, включая HIGH/CRITICAL. Debian CVE выше — только находки исходного удалённого образа.

## Фактические отчёты в `reports/`

- `build.txt` — проверенные version/tag, timestamp, image ID, CVE counts и совпавший archive config ID / Trivy image ID.
- `calculator-0.1.0.tar` — финальный archive image.
- `trivy-image.json` — финальный CVE scan образа.
- `trivy-config.json` — повторная локальная проверка Dockerfile: 20 успешных, 0 неуспешных проверок.
- `trivy-fs.json` — повторная локальная проверка production pins в `requirements.txt`: 15 пакетов, 0 vulnerability entries с CVE ID.
- `pip-audit.json` — проверка pinned runtime dependencies.
- `semgrep-app.json` и `semgrep-lab.json` — Semgrep findings API и лабораторного образца.
- `trivy-alpine-base.json`, `trivy-python-base.json` и `trivy-bookworm-initial.json` — результаты исследования или summary ранее проверенных base images; не являются отчётом финального образа.
