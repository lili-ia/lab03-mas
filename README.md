# lab03-mas

Лабораторна робота № 3: мультиагентна система на Google ADK 2.x, яка за описом події складає контракт для RabbitMQ. Проєктувальник пише чернетку, код перевіряє формальні правила, два рецензенти паралельно оцінюють її, архітектор приймає або повертає на доопрацювання.

- `contract-team/app/` - схеми, агенти, детерміновані вузли, граф, базова лінія, координатор, пошук у базі знань;
- `contract-team/tests/unit/` - тести з підмінною моделлю, без звернень до API;
- `contract-team/eval/` - запити, повні результати запусків (`outputs/`), таблиці CSV, оцінка якості за рубрикою (`blind/`); `outputs_before/` - запуски до виправлень, описаних у звіті;
- `docs/` - [звіт](docs/report/), трасування, журнали, знімки екрана;
- [`MAS-CARD.md`](MAS-CARD.md) - паспорт системи.

## Запуск

Потрібні [uv](https://docs.astral.sh/uv/) та Agents CLI (`uv tool install google-agents-cli`). Скопіюйте `.env.example` у `.env` і впишіть `GEMINI_API_KEY`.

```bash
cd contract-team
agents-cli install
uv run pytest tests/unit                          # ключ не потрібен
uv run python run_cli.py "Користувач переглянув сторінку. Подію читають сервіс сесій і дашборд."
uv run python run_cli.py "..." --no-kb            # без агента-дослідника
uv run python run_cli.py "..." --mode solo        # один агент
uv run python run_cli.py "..." --mode coordinator # LLM-координатор з експертами
agents-cli playground
agents-cli lint

uv run python -m eval.run_experiment              # готові запуски не повторюються
uv run python -m eval.run_coordinator
uv run python -m eval.blind                       # підготовка звітів до оцінки
```

Звіт і трасування кожного запуску `run_cli.py` зберігаються в `runs/`.

## База знань (необов'язково)

Агент-дослідник шукає проєктні рішення в базі знань [лабораторної роботи № 2](https://github.com/lili-ia/lab02-knowledge). Клонуйте її, проіндексуйте сховище за її README і вкажіть у `.env` три повні шляхи: `KB_AGENT_PATH`, `CHROMA_PATH`, `OBSIDIAN_VAULT`. Без `KB_AGENT_PATH` команда працює без дослідника.

## Звіт

```bash
typst compile --root . docs/report/report.typ
```
