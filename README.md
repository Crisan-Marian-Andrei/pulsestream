# PulseStream: market sentiment analyzer

**Repository:** [github.com/Crisan-Marian-Andrei/pulsestream](https://github.com/Crisan-Marian-Andrei/pulsestream)

## Description

PulseStream tracks keywords (for example `tesla`, `nvidia`, `openai`, `apple`) in **Google News** and **Hacker News**. It saves the collected texts without duplicates, gives each one a sentiment label (negative, neutral or positive) using a HuggingFace model, and shows the results in a dashboard: the average sentiment per day, how many mentions fall under each label, the list of mentions and the log of collection runs.

```
Google News RSS, Hacker News -> collection + cleaning -> database (SQLite)
                                                             |
                                      SentimentAnalyzer <----+----> StatsRepository
                                                                          |
                                                          Flask API (/api/*) -> dashboard
```

## Technologies

- **Language:** Python 3.13
- **Collection:** requests, feedparser, BeautifulSoup, langdetect, APScheduler for periodic runs
- **Database:** SQLAlchemy 2.0 with SQLite (written to also work with PostgreSQL, but only tested on SQLite)
- **NLP:** HuggingFace Transformers, PyTorch (CPU only)
- **Evaluation:** pandas, scikit-learn, Jupyter
- **API and interface:** Flask, Jinja2, htmx, Chart.js, Flatpickr
- **Deployment:** Docker, docker-compose, Gunicorn
- **Tests:** pytest
- **Collaboration:** Git, personal branches, pull requests with review

## Getting it running

```bash
git clone https://github.com/Crisan-Marian-Andrei/pulsestream.git
cd pulsestream
python -m venv .venv && source .venv/bin/activate
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
```

PyTorch is installed separately from the CPU index because the default build ships with GPU support and takes up several GB. The first analysis downloads the model (about 500 MB).

The app doesn't read a `.env` file by itself, so export these variables in your shell (see `.env.example`):

| Variable | Default | What it's for |
|---|---|---|
| `DATABASE_URL` | `sqlite:///app.db` | where the database lives |
| `SENTIMENT_MODEL` | `cardiffnlp/twitter-roberta-base-sentiment-latest` | which model scores the texts |

`sqlite:///app.db` is a relative path, so it depends on the folder you start the program from. The CLI and the API must read the same database: use an absolute path (`sqlite:////absolute/path/app.db`) or start everything from the project root.

## Usage

```bash
python -m app.cli run --keyword tesla     # one run for a keyword (created if it doesn't exist)
python -m app.cli worker                  # all keywords, every interval_minutes, until Ctrl+C
python run.py                             # starts the API and the dashboard
```

`run` prints a summary at the end, for example `{'fetched': 119, 'inserted': 108, 'scored': 108}`.

Or run both the web dashboard and the background worker with Docker:

```bash
docker compose up --build          # builds and starts web (http://localhost:5000) and worker
docker compose restart worker      # reloads scheduled jobs after adding/removing keywords
docker compose down                # stops containers while keeping the database and model cache
```

## Tests

```bash
python -m pytest -m "not slow"    # fast: collection, cleaning, pipeline, database, stats, API
python -m pytest -m slow          # loads the real model and checks accuracy on the labelled set
```

The tests need no internet access and leave no files behind: the collectors are tested on real responses saved in `tests/fixtures/`, the database and Flask API tests use an in-memory SQLite database, and the pipeline is tested with fake objects instead of the database and the model.

## How the models did

Three models were compared on 100 English texts (news headlines and Hacker News comments): 44 neutral, 36 negative and 20 positive, with labels checked one by one. A model that always answered "neutral" would get 44%.

| Model | Accuracy | Time per 16 texts (CPU) |
|---|---|---|
| `cardiffnlp/twitter-roberta-base-sentiment-latest` | 0.57 | about 2 s |
| `j-hartmann/sentiment-roberta-large-english-3-classes` | 0.57 | about 7 s |
| `distilbert-base-uncased-finetuned-sst-2-english` | 0.46 | about 1 s |

`cardiffnlp` is the default: it's as good as the big model and about three times faster. The set is small (only 20 positive texts), so differences of a few points don't mean much. The full breakdown is in `notebooks/evaluare.ipynb`.

## Individual contributions

### Crisan Marian-Andrei: database and sentiment analysis
- The models for the four tables (keywords, documents, sentiments, run log) with their relations and constraints, and the database session (`SessionLocal`, `init_db`, foreign keys turned on for SQLite).
- All the repository classes, so nobody else on the team has to write a query: `KeywordRepository` (including `get_or_create`, and `delete`, which cascades to everything belonging to the keyword), `DocumentRepository` (`add_many` with deduplication, `get_unscored`, the mentions list with optional filters and paging), `SentimentRepository` and `PipelineRunRepository`, with a run status worked out from the data.
- The dashboard statistics in `StatsRepository`, written directly in SQL with `GROUP BY`: the average sentiment per day (`timeline`), how many mentions fall under each label (`distribution`) and which mentions stand out (`top_mentions`).
- `SentimentAnalyzer`: the model only loads on the first call, texts are processed in batches of 16 and truncated to 512 tokens, and `analyze()` returns one result per text, in the same order as the input, with the label, the confidence and the probability of each class.
- The 100-text labelled set and the notebook comparing three models (accuracy against the always-neutral baseline, confusion matrix, accuracy per group, speed on CPU), which led to the choice of the default model.
- The tests, using an in-memory SQLite database and test data with cases that should be ignored (another keyword, another model), plus one that checks the model's accuracy; the configuration (`.env.example`, `requirements.txt`, `pytest.ini`) and the agreements on the data format with Bogdan and on the methods the API needed with Darius.

### Stroe Bogdan-Cristian-Gabriel: data collection and pipeline
- Every collected text becomes a `RawItem`, no matter the source. `BaseSource` ensures that every source has a `fetch` operation, and the registry (`registry.py`) creates each source by name, so a new source means a new class and one line in the registry.
- The **Google News** connector (`RssNewsSource`) downloads the RSS feed for a keyword. `strip_publisher` removes the publisher name from the end of each title, `to_utc_datetime` converts the date to UTC, and `parse_feed` skips incomplete entries and turns the rest into `RawItem` objects.
- **Hacker News** data comes from the free Algolia search API, through `HackerNewsSource`, which fetches **stories** and **comments** separately; the date filter is applied by the API itself. `parse_hits` turns them into `RawItem` objects, and comments get the title of their discussion and a link built with `item_url`.
- The **cleaning** is done by `clean_text`: it removes HTML tags and links, decodes HTML entities and collapses repeated spaces. Its result is deterministic, so identical texts get the same content hash. `detect_language` returns the language code, or `"unknown"`.
- The **pipeline** is the `Pipeline` class, which receives its sources, analyzer and repositories from outside, so it can be tested with fake objects. `collect` skips empty, irrelevant or non-English texts and sources that don't respond, `score` sends unscored documents to the model in batches, and `run` does a full run and records it in `pipeline_runs`.
- The **commands** are in `cli.py`: `run` does a single run for one keyword, while `worker` uses APScheduler to run every keyword at its own interval, one job at a time.
- The **tests**: 28 tests that need no internet access, thanks to responses saved in `tests/fixtures/` and fake objects such as `FakeSource`.

### Voaides Darius: API and interface
- The Flask application factory (`create_app`) with per-request SQLAlchemy session management (`flask.g` + `teardown_appcontext`) and injectable `session_factory`, so the app runs against `SessionLocal` in production and an in-memory SQLite database in tests.
- Two cleanly separated blueprints: `routes_api.py` (JSON REST API under `/api`) and `routes_web.py` (HTML pages and HTMX partials).
- The REST API endpoints: `/api/keywords` (`GET`, `POST`, `DELETE`), `/api/stats/timeline`, `/api/stats/distribution`, `/api/mentions` (filterable by keyword, label, source, date range, order and paginated) and `/api/runs` (`GET` to list recent runs, `POST` to trigger a run in a background thread).
- The responsive three-page dashboard (**Overview**, **Mentions**, **Keywords**) built with Jinja2 template inheritance, a shared modular CSS system (`base.css`, `global.css`, reusable table cards and badges), and view-model classes in `app/api/components/` (`KPICard`, `Mention`, `SentimentInfo`, `RunInfo`).
- Live interactivity with **HTMX** (no page reloads): a reusable `filter_bar` macro shared between Overview and Mentions (keyword, source, sentiment, and a Flatpickr range calendar with Reset), server-side pagination (`Previous` / `Next` preserving active filters), and Keywords management (add, delete with cascade refresh, and **Run now** with automatic 2-second polling on *Recent Runs* while a job is `Running`).
- Interactive **Chart.js** visualizations on Overview: a dual-axis *Sentiment Timeline* (daily average sentiment score + volume bars) and a *Label Distribution* doughnut chart with total count and breakdown, both updating automatically on HTMX filter swaps.
- The **tests** (`tests/test_api.py`): 10 Flask `test_client` unit tests covering every REST API endpoint and web/HTMX route against an in-memory SQLite database with a mocked pipeline runner (no network access).
- The **Docker** setup (`Dockerfile`, `.dockerignore`, `docker-compose.yml`) running the Gunicorn web server and the APScheduler worker with persistent volumes for the SQLite database and the HuggingFace model cache.

## Difficulties and solutions

### Database and sentiment analysis (Marian)
| Problem | Solution |
| --- | --- |
| SQLite doesn't check foreign keys unless you ask it to. | `PRAGMA foreign_keys=ON` is turned on for every connection. |
| The same news story kept showing up under two keywords, but the global uniqueness rules only saved it the first time. | Both constraints were moved to be per keyword, at once, because `external_id` kept blocking the article. |
| Dates arrived as ISO strings, and Google News IDs were longer than 200 characters. | One rule: no timezone, always UTC, everywhere; the ID limit was raised to 512. |
| `IntegrityError` fires for any broken constraint: with `content_hash` missing, every document was rejected silently. | The error message gets logged and the tests check the exact number of rows saved. |
| In `get_unscored`, a model filter in `WHERE` hid documents already scored by another model. | The filter sits in the `JOIN` condition; a test with two models caught it. |
| A few tests passed without checking anything (a duplicated test name, a misplaced `return`). | The code is broken on purpose now and then to make sure the test really fails. |
| Product-launch headlines were labelled inconsistently, and the positives were mostly short headlines. | One labelling rule, longer comments added, and accuracy reported per group. |
| The models call a lot of texts "neutral" when the sentiment is only implied. | The score is compared against the always-neutral baseline, with the limits written in the notebook. |

### Data collection and pipeline (Bogdan)
| Problem | Solution |
| --- | --- |
| Reddit closed new access to its API in October 2026. | **Google News** and **Hacker News** are used instead, both free and without an API key. |
| Google News doesn't give the text of the article, only the headline. | The sentiment of news is computed on the title. |
| Short headlines were detected as the wrong language ("Tesla stock rises" as Swedish) and thrown away. | The language filter is applied only to texts with at least 6 words; the problem was found by a test. |
| Search results included texts without the keyword (a Kubernetes article for "tesla"). | Only texts that contain the keyword in the title or the text are kept. |
| One source that didn't respond stopped the whole run. | Network errors are caught for each source separately. |
| The worker ran the jobs in parallel and scored the same documents twice. | The scheduler uses a single thread, so the jobs run one at a time. |
| Jobs waiting in line were skipped ("was missed by 5s"). | `misfire_grace_time=None` and `coalesce=True` make late jobs run anyway. |
| Installing PyTorch with GPU support filled `/tmp`, which is in RAM on Arch. | The CPU version of PyTorch is installed instead. |

### API and interface (Darius)
| Problem | Solution |
| --- | --- |
| Running the pipeline from the **Run now** button blocked the Flask request for 20–40 seconds during CPU inference. | Collection runs in a daemon `threading.Thread` sharing the singleton `SentimentAnalyzer`, while *Recent Runs* polls every 2 seconds via HTMX until no run is `Running`. |
| Chart.js rendered clipped `300x150` canvases after HTMX filter swaps because `htmx:afterSwap` fired before the grid layout settled. | Chart rendering was moved to `htmx:afterSettle` wrapped in `requestAnimationFrame`, with explicit `width/height: 100%` on the canvas elements. |
| Native HTML `<input type="date">` only picks a single day, and the SQL filter `published_at < date_to` excluded articles from the end date. | Integrated **Flatpickr** in `range` mode with hidden `date_from`/`date_to` inputs, adding `+1 day` to `date_to` on the server so the end date is inclusive. |
| Responsive tables needed stacked cards on mobile and pixel-aligned multi-column grids on desktop without duplicating HTML. | Used `display: contents` on mobile grouping wrappers inside desktop media queries so all fields align directly under the table header columns. |
| Running PyTorch inside Docker saturated all host CPU cores and caused the UI to lag, while `worker` restarted in a loop on an empty database. | Limited PyTorch with `OMP_NUM_THREADS=2` and `MKL_NUM_THREADS=2` in `docker-compose.yml` and switched `worker` to `restart: on-failure`. |

## Screenshots

### Overview
![Overview dashboard](docs/overview.png)

### Mentions
![Mentions page](docs/mentions.png)

### Keywords & Recent Runs
![Keywords page](docs/keywords.png)
