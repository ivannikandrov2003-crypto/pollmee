# Pollmee

Interview Engine для исследований с синтетическими респондентами. Проект создан
как рефакторинг `neuro-respondent`: бизнес-модель отделена от FastAPI, LLM,
хранилища и frontend.

## Что реализовано

- создание интервью и детерминированная генерация или загрузка пула;
- цепочка ответа `direct fact → context selection → prompt → LLM/fallback`;
- параллельный опрос пула с настраиваемым лимитом;
- отдельный analysis pipeline с summary и chart repair;
- task overlays, дополнительные инструкции и categorization framework;
- адаптеры Ollama, Claude/OmniRoute, Yandex AI и GigaChat через
  единый `ChatModel.generate()`;
- SQLite storage: каждое интервью хранится целиком как JSON-документ;
- Vue 3 frontend, разбитый на API client, composable и компоненты;
- генерация связанных профилей: возраст, семья, занятость, график и формат
  работы, дорога, доход, потребительское поведение и каналы покупок;
- встроенная география из 30 городов РФ с проверкой доступности магазинов и
  доставок для выбранного города;
- training-зависимости вынесены в optional extra.

## Запуск

Требуются Python 3.12+ и Node.js.

```bash
cp .env.example .env
uv sync --extra dev
uv run uvicorn app.main:app --reload
```

Во втором терминале:

```bash
cd frontend
npm install
npm run dev
```

По умолчанию используется `LLM_PROVIDER=rules`, поэтому приложение работает без
внешней модели. Для Ollama измените переменную на `ollama` и настройте
`OLLAMA_BASE_URL`/`OLLAMA_MODEL`.

### Локальная проверка интерфейса без LLM

Внешний сервер, отдельная СУБД, API-ключи и Ollama для этого не нужны. Достаточно двух локальных
процессов: backend и frontend. Если `uv` не установлен, используйте обычный Python:

```bash
cd /Users/shib1e/Documents/pollmee
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
LLM_PROVIDER=rules .venv/bin/python -m uvicorn app.main:app --reload
```

Во втором терминале:

```bash
cd /Users/shib1e/Documents/pollmee/frontend
npm ci
npm run dev
```

Откройте `http://localhost:5173`. После первого запуска устанавливать зависимости
заново не требуется: достаточно последних команд запуска backend и frontend.
Изменения Vue/CSS отображаются через Vite, изменения Python перезапускают backend
при включённом `--reload`.

Режим `rules` подходит для проверки визуала и сценариев: создание исследования,
опрос, просмотр ответов, фильтры, кросс-таблицы и сравнение сегментов. Для проверки
попробуйте вопросы «Сколько вам лет?», «Где живете?», «Какой магазин вы обычно
выбираете?», «Как часто покупаете товары для дома?».
Известные факты берутся из профиля, остальные ответы формируются по простым
шаблонам. Смысловая LLM-категоризация и LLM-сводки в этом режиме отключены;
ответы без категорий группируются по первым словам текста.

**Исследования сохраняются в локальной SQLite.** Обновление страницы, остановка
и автоматический перезапуск backend сохраняют историю. Новая вкладка браузера
использует то же серверное хранилище.

Если порт `8000` занят другим приложением, используйте `8001` и укажите его
frontend через переменную окружения:

```bash
# Терминал backend, из корня проекта
LLM_PROVIDER=rules .venv/bin/python -m uvicorn app.main:app --reload --port 8001

# Терминал frontend, из frontend/
VITE_API_BASE=http://127.0.0.1:8001 npm run dev
```

### Пул респондентов и параметры исследования

- Пул создаётся один раз на чат и сохраняется для всех его вопросов и повторного
  открытия чата, в том числе после перезапуска backend.
- Пустой seed означает случайную генерацию. Фактический seed возвращается API
  и отображается в заголовке исследования.
- Для повторения пула задайте тот же seed, число респондентов, исходные данные
  и версию правил генерации. Seed не гарантирует идентичные ответы внешней LLM.
- Название, цель и описание аудитории сохраняются с исследованием. Описание
  аудитории пока является заметкой и не управляет квотами или генерацией.
- Инструкции и framework категоризации фиксируются при создании чата. Изменение
  файлов исследования влияет только на новые чаты.
- В `provenance` сохраняются seed, SHA-256 профилей и исходного кода правил,
  промптов, сценариев и LLM-адаптеров, настройки модели без ключей доступа.
  Каждый результат вопроса содержит фактические сообщения и ответы вызовов LLM
  с именем модели и провайдера; в режиме `rules` список вызовов пуст.
- Материалы и полный текст запросов в `provenance` — часть данных исследования.
  Сейчас они доступны через API, отдельного экрана для них нет.
- История предыдущих ответов пока не передаётся в промпт следующего вопроса:
  фиксированный пул не означает диалоговую память модели.

Пример создания исследования с повторяемым пулом:

```bash
curl -X POST http://localhost:8000/api/v1/interviews \
  -H 'Content-Type: application/json' \
  -d '{"title":"Покупки для дома","objective":"Изучить привычки","audience":"Тестовый пул","respondent_count":8,"seed":42}'
```

Для Claude через локальный OmniRoute запустите OmniRoute и задайте в `.env`:

```dotenv
LLM_PROVIDER=claude
ANTHROPIC_API_KEY=<omniroute-api-key>
ANTHROPIC_MODEL=kr/claude-sonnet-4.5
ANTHROPIC_BASE_URL=http://localhost:20128/v1
```

Эта модель будет использоваться для ответов респондентов, категоризации
и summary. Также поддерживаются значения `anthropic` и `omniroute` для
`LLM_PROVIDER`.

Интервью и вся история вопросов сохраняются между перезапусками в
`data/pollmee.sqlite3`. Путь можно изменить в `.env`:

```dotenv
INTERVIEW_DATABASE_PATH=data/pollmee.sqlite3
```

В SQLite хранятся служебные поля для поиска и полный JSON-документ интервью.
Файлы локальной базы и её WAL автоматически исключены из Git.

## API

- `POST /interviews` — создать интервью;
- `GET /interviews` — получить историю интервью;
- `POST /interviews/{id}/questions` — задать вопрос всему пулу;
- `GET /interviews/{id}` — получить состояние и историю;
- `POST /interviews/{id}/close` — завершить интервью, сохранив его в истории;
- `DELETE /interviews/{id}` — удалить сессию;
- `GET /interviews/{id}/profile-quality` — проверить заполненность и согласованность профилей;
- `POST /interviews/{id}/questions/{question_id}/analytics` — фильтры, кросс-таблица и сравнение сегментов;
- `GET /health` — healthcheck.

Те же маршруты доступны под `/api/v1`. Интерактивная схема —
`http://localhost:8000/docs`.

Пример:

```bash
curl -X POST http://localhost:8000/interviews \
  -H 'Content-Type: application/json' \
  -d '{"respondent_count": 8, "seed": 42}'
```

## Task-specific данные

В `POST /interviews` можно передать `task_dir`. Поддерживаются:

```text
skill.md
additional_context.md
response_categorization_framework.md
respondents.json
profile_overlay.json
```

Overlay глубоко объединяется с профилем и не изменяет исходные данные.
Если задан `response_categorization_framework.md` и включена LLM, движок сначала
строит план по этому документу, затем классифицирует ответы по выбранному плану.
При ошибке построения плана ответы сохраняются без категорий; произвольная
система категорий вместо заданной не создаётся.

Чтобы подключать одну директорию исследования ко всем новым интервью по
умолчанию, задайте её в `.env`:

```dotenv
NEURO_RESPONDENT_DOCS_DIR=data/researches/yogurt-test
```

Или передайте переменную только для текущего запуска:

```bash
NEURO_RESPONDENT_DOCS_DIR=data/researches/yogurt-test \
  uv run uvicorn app.main:app --reload
```

Если запрос `POST /interviews` содержит `task_dir`, директория из запроса имеет
приоритет над `NEURO_RESPONDENT_DOCS_DIR`.

## Архитектура

```text
app/
  api/             FastAPI routes, DTO, dependencies
  application/     use cases и orchestration
  core/            config и общие ошибки
  domain/          чистые модели интервью
  integrations/    LLM, storage, docs
  prompts/         prompt builders
  rules/           детерминированная логика
  workers/         граница будущих background jobs
frontend/src/
  api/             HTTP client
  composables/     состояние интервью
  components/      UI-компоненты
```

Domain и application не импортируют FastAPI. Prompt builders не выбирают
контекст и не вызывают модель. API только валидирует DTO и запускает use cases.

## Проверки

```bash
uv run pytest -q
uv run ruff check app tests
uv run mypy app
cd frontend && npm run build
```

Training-инструменты устанавливаются отдельно: `uv sync --extra training`.
