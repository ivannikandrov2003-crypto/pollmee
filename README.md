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
