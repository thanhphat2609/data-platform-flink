# Codemap

Where to find what. **Add a line when you add a file**: CI checks that every file in `apps`, `infrastructure`, `scripts` and `tests` is here.

## The repository

| Place | What it is |
|---|---|
| `apps/api/` | the API |
| `apps/runner/` | checks and starts jobs with Python in them |
| `apps/web/` | the web app |
| `infrastructure/` | the Flink image, the master, the worker, and the local cluster |
| `tests/` | tests against a running cluster |
| `scripts/` | tools for the repository |
| `docs/` | these pages |
| `.github/` | CI, the pull request template, code owners |
| `.devcontainer/` | the Codespace |
| `Makefile` | the commands: `make help` |
| `pyproject.toml` | settings of pytest and ruff |

## The API

| File | What it does |
|---|---|
| `apps/api/Dockerfile` | The image of the API |
| `apps/api/.dockerignore` | What the image does not need |
| `apps/api/pyproject.toml` | What it depends on |
| `apps/api/uv.lock` | The exact versions |
| `apps/api/app/main.py` | The server: start, routes, errors of Flink and Kafka as answers |
| `apps/api/app/config.py` | Settings from `DPF_...` environment variables |
| `apps/api/app/services.py` | Builds everything the server needs, once |
| `apps/api/app/loop.py` | Work that is done again and again while the server runs |
| `apps/api/app/api/deps.py` | Who is asking and what they may do, the database, and the guard against other sites |
| `apps/api/app/api/code.py` | What people write, SQL or Python, and what Flink says about it |
| `apps/api/app/api/auth.py` | Sign in and out, change the own password |
| `apps/api/app/api/tables.py` | Tables, topics, and the preview of a topic |
| `apps/api/app/api/worksheets.py` | A person's worksheets |
| `apps/api/app/api/queries.py` | Live queries: check, run, read, stop, history |
| `apps/api/app/api/jobs.py` | Jobs and their versions |
| `apps/api/app/api/job_actions.py` | Deploy, stop, log |
| `apps/api/app/api/trials.py` | Test a version, stop a test, and what tests have shown |
| `apps/api/app/api/functions.py` | Python functions: make, change, try |
| `apps/api/app/api/cluster.py` | Workers and free slots of each cluster |
| `apps/api/app/api/connections.py` | Connections to databases, and what is in them |
| `apps/api/app/api/lake.py` | The files of each table of the lake, and work on them |
| `apps/api/app/api/batch_jobs.py` | Batch jobs: make, change, pause, start, check |
| `apps/api/app/api/batch_runs.py` | One run: look, cancel, go on, log |
| `apps/api/app/api/people.py` | People, roles, new passwords |
| `apps/api/app/api/reviews.py` | Versions that wait for an admin |
| `apps/api/app/api/alerts.py` | Alerts and their channels |
| `apps/api/app/api/audit.py` | Who changed what |
| `apps/api/app/api/health.py` | The numbers of a job over time; what needs attention |
| `apps/api/app/api/advice.py` | Which jobs are too small or too large |
| `apps/api/app/db/base.py` | What all tables of the platform's own database share |
| `apps/api/app/db/models.py` | People, tables, worksheets, jobs and runs |
| `apps/api/app/db/operations.py` | Audit log, alerts, samples of jobs, unused state |
| `apps/api/app/db/trials.py` | Tests of versions |
| `apps/api/app/db/functions.py` | Python functions and their versions |
| `apps/api/app/db/lake.py` | Sizes of the tables of the lake, and the work on them |
| `apps/api/app/db/session.py` | The connection and the migrations |
| `apps/api/app/flink/gateway.py` | Client of the SQL Gateway: sessions, statements, results page by page |
| `apps/api/app/flink/errors.py` | Finds the useful sentence, the line and the column in Flink's errors |
| `apps/api/app/flink/statements.py` | Allows one `SELECT` only; finds the names in a query |
| `apps/api/app/flink/jobmanager.py` | Client of the JobManager: jobs, saved state, stop, errors, logs |
| `apps/api/app/flink/runner.py` | Client of the runner |
| `apps/api/app/flink/metrics.py` | From Flink's metrics to the four numbers of a job |
| `apps/api/app/jobs/deployer.py` | Deploys, replaces, stops; goes back when a version is not healthy |
| `apps/api/app/jobs/health.py` | Waits for free slots, for a healthy job, for its end |
| `apps/api/app/jobs/watcher.py` | Looks at the cluster all the time and writes down how jobs are doing |
| `apps/api/app/jobs/alerting.py` | Alerts about streaming jobs |
| `apps/api/app/jobs/reviews.py` | Which version may run |
| `apps/api/app/jobs/cleanup.py` | Deletes saved state that nobody goes back to |
| `apps/api/app/jobs/status.py` | The words for how a deployment is doing |
| `apps/api/app/jobs/statements.py` | From a version to the statements and settings for Flink |
| `apps/api/app/jobs/plan.py` | Columns of a query, and whether it fits its table |
| `apps/api/app/jobs/engines.py` | The two ways to start a job: the SQL Gateway, or the runner |
| `apps/api/app/functions/store.py` | Versions of functions; which ones a query calls |
| `apps/api/app/jobs/store.py` | Reads and writes jobs, versions and deployments |
| `apps/api/app/jobs/logs.py` | The log lines of one job |
| `apps/api/app/trials/tester.py` | Runs a test beside the job, and cleans up after it |
| `apps/api/app/trials/work.py` | What a test sends to Flink, with a topic of its own for the results |
| `apps/api/app/trials/compare.py` | What is different between the results of two versions |
| `apps/api/app/trials/store.py` | Finds tests, and says in a sentence what they have shown |
| `apps/api/app/queries/runner.py` | Runs live queries with their limits, and keeps the rows |
| `apps/api/app/queries/changelog.py` | Turns Flink's changes into the rows as they are now |
| `apps/api/app/tables/ddl.py` | From a saved table to `CREATE TABLE` |
| `apps/api/app/tables/check.py` | Lets Flink try a table before it is saved |
| `apps/api/app/tables/infer.py` | Guesses columns and types from JSON messages |
| `apps/api/app/tables/topics.py` | Lists and creates Kafka topics, and reads their newest messages |
| `apps/api/app/users/passwords.py` | Hashes and checks passwords |
| `apps/api/app/users/sessions.py` | Sign-in sessions |
| `apps/api/app/users/first_admin.py` | Creates the first person from the settings |
| `apps/api/app/users/roles.py` | What each role may do |
| `apps/api/app/users/attempts.py` | Slows down whoever guesses passwords |
| `apps/api/app/connections/secrets.py` | Encrypts passwords |
| `apps/api/app/connections/jdbc.py` | The address of a database for Flink |
| `apps/api/app/connections/cdc.py` | What Flink needs to follow a table of a database |
| `apps/api/app/connections/types.py` | From types of a database to types of Flink |
| `apps/api/app/connections/browse.py` | Asks a database for its tables, columns and keys |
| `apps/api/app/lake/catalog.py` | Client of the catalog: make, change and drop tables |
| `apps/api/app/lake/types.py` | Types of the lake; which change of a type fits |
| `apps/api/app/lake/options.py` | What Flink needs to read and write the lake |
| `apps/api/app/lake/tables.py` | Makes a table and lets Flink try it |
| `apps/api/app/maintenance/numbers.py` | How the files of a table are doing, from the catalog |
| `apps/api/app/maintenance/plan.py` | Decides what a table needs, and when it pays off |
| `apps/api/app/maintenance/planner.py` | Measures all tables, all the time, and asks for work |
| `apps/api/app/maintenance/keeper.py` | Does the work, one piece at a time, as short jobs |
| `apps/api/app/maintenance/outcome.py` | Reads from the log whether it went well |
| `apps/api/app/maintenance/store.py` | Finds and saves sizes and work |
| `apps/api/app/batch/status.py` | The words for how runs and tasks are doing |
| `apps/api/app/batch/schedule.py` | Next times, periods, past days |
| `apps/api/app/batch/tasks.py` | Checks the graph; puts the period into the SQL |
| `apps/api/app/batch/store.py` | Reads and writes jobs, versions and runs |
| `apps/api/app/batch/runner.py` | Starts, watches and repeats tasks, all the time |
| `apps/api/app/operations/audit.py` | Writes down who did what |
| `apps/api/app/operations/alerts.py` | Saves alerts, and sends them to webhooks |
| `apps/api/app/operations/sampler.py` | Takes the numbers of running jobs |
| `apps/api/app/operations/advice.py` | The rules for the size of a job |
| `apps/api/migrations/env.py` | Runs migrations (Alembic) |
| `apps/api/migrations/script.py.mako` | The template of a new migration |
| `apps/api/migrations/versions/0001_live_sql.py` | Users, tables, worksheets, history |
| `apps/api/migrations/versions/0002_streaming_jobs.py` | Jobs, versions, deployments, tables with a key |
| `apps/api/migrations/versions/0003_batch_jobs.py` | Connections, batch jobs, runs |
| `apps/api/migrations/versions/0004_operations.py` | Roles, teams, reviews, audit log, alerts, samples |
| `apps/api/migrations/versions/0005_python.py` | Functions; Python in jobs; the cluster of a deployment |
| `apps/api/migrations/versions/0006_lake.py` | Tables of the lake, copies, and a place for the catalog |
| `apps/api/migrations/versions/0007_maintenance.py` | Sizes of the tables of the lake, and the work on them |
| `apps/api/migrations/versions/0008_trials.py` | Tests of versions |
| `apps/api/migrations/versions/0009_no_ingestions.py` | Copies are normal jobs |
| `apps/api/tests/conftest.py` | The server with a real Postgres and a stand-in for Flink |
| `apps/api/tests/fake_gateway.py` | The stand-in for the SQL Gateway |
| `apps/api/tests/fake_cluster.py` | The stand-in for the JobManager |
| `apps/api/tests/fake_runner.py` | The stand-in for the runner |
| `apps/api/tests/fake_catalog.py` | The stand-in for the catalog |
| `apps/api/tests/test_auth.py` | Sign-in; every route needs a person |
| `apps/api/tests/test_changelog.py` | Changed and deleted rows |
| `apps/api/tests/test_ddl.py` | `CREATE TABLE`, and types that try to break out of it |
| `apps/api/tests/test_deployments.py` | Deploy, go back, stop, crash, log |
| `apps/api/tests/test_trials.py` | A version is tested, and the job does not notice |
| `apps/api/tests/test_advice.py` | The rules for the size of a job |
| `apps/api/tests/test_infer.py` | Guessing types |
| `apps/api/tests/test_jobs.py` | Jobs and versions, checks, tables for results |
| `apps/api/tests/test_queries.py` | Rows, stop, limits, errors |
| `apps/api/tests/test_statements.py` | What may run and what may not |
| `apps/api/tests/test_tables.py` | Saving tables, wrong input, topics |
| `apps/api/tests/test_worksheets.py` | Worksheets are private |
| `apps/api/tests/test_types.py` | Types of MySQL and SQL Server |
| `apps/api/tests/test_schedule.py` | Schedules, time zones, periods |
| `apps/api/tests/test_connections.py` | Connections, and passwords that never come back |
| `apps/api/tests/test_batch.py` | Order, retries, skips, cancel, past days, jobs after jobs |
| `apps/api/tests/test_replace.py` | A task replaces a whole table, and nothing else fills it |
| `apps/api/tests/test_roles.py` | Every route with every role; teams; people; passwords |
| `apps/api/tests/test_reviews.py` | What waits cannot run |
| `apps/api/tests/test_operations.py` | Audit log, alerts, numbers, old state |
| `apps/api/tests/test_python.py` | Functions and their versions, jobs in Python, moving between clusters |
| `apps/api/tests/test_lake.py` | Types, tables, what the catalog is told |
| `apps/api/tests/test_maintenance.py` | When files need work, and what becomes of it |

## The runner

| File | What it does |
|---|---|
| `apps/runner/Dockerfile` | Its image, built from the Flink image |
| `apps/runner/.dockerignore` | What the image does not need |
| `apps/runner/server.py` | Takes work over HTTP; one process for each piece, with a time limit |
| `apps/runner/launch.py` | That process: reads the question, writes the answer |
| `apps/runner/user_code.py` | Loads the Python of users, tries functions, finds the line of a mistake |
| `apps/runner/flink.py` | With PyFlink: checks functions, plans, checks and starts jobs |
| `apps/runner/lake.py` | Merges and deletes files of the lake, as a short job |
| `apps/runner/tests/test_runner.py` | Right values, mistakes, code that never ends |

## The web app

| File | What it does |
|---|---|
| `apps/web/Dockerfile` | Builds the app and serves it with Caddy |
| `apps/web/.dockerignore` | What the image does not need |
| `apps/web/Caddyfile` | Serves the files, and sends `/api` to the API |
| `apps/web/package.json` | Commands and dependencies |
| `apps/web/package-lock.json` | The exact versions |
| `apps/web/tsconfig.json` | TypeScript settings |
| `apps/web/vite.config.ts` | Build, development server |
| `apps/web/.prettierrc.json` | Formatting |
| `apps/web/.prettierignore` | What is not formatted |
| `apps/web/playwright.config.ts` | Settings of the browser tests |
| `apps/web/index.html` | The page that loads the app |
| `apps/web/public/favicon.svg` | The icon of the browser tab |
| `apps/web/src/main.tsx` | Starts the app and loads the styles |
| `apps/web/src/App.tsx` | The shell and the routes |
| `apps/web/src/nav.ts` | The pages in the menu |
| `apps/web/src/brand.ts` | The product's name |
| `apps/web/src/api.ts` | The only file that calls the API |
| `apps/web/src/types.ts` | What the API sends and takes |
| `apps/web/src/types.operations.ts` | The same, for those who look after the platform |
| `apps/web/src/types.lake.ts` | The same, for the files of the lake |
| `apps/web/src/auth.tsx` | Who is signed in, and what they may do |
| `apps/web/src/theme.ts` | Light or dark |
| `apps/web/src/format.ts` | Dates, times and values in words |
| `apps/web/src/vite-env.d.ts` | Types of the build tool |
| `apps/web/src/components/Brand.tsx` | The mark and the name |
| `apps/web/src/components/Sidebar.tsx` | The menu |
| `apps/web/src/components/ui.tsx` | Page header, labelled field, loading data |
| `apps/web/src/components/states.tsx` | Loading, empty, error, not found |
| `apps/web/src/components/ReadFromSelect.tsx` | Where in the topics to start |
| `apps/web/src/components/StatusBadge.tsx` | A status as icon, word and color |
| `apps/web/src/components/Dialog.tsx` | A dialog that keeps the focus inside |
| `apps/web/src/components/ConfirmDelete.tsx` | Asks before something is deleted |
| `apps/web/src/components/ErrorBoundary.tsx` | Keeps the menu when a page fails |
| `apps/web/src/components/CodeEditor.tsx` | The editor for SQL and Python: names while typing, mistakes underlined |
| `apps/web/src/components/editorTheme.ts` | The look of the editor |
| `apps/web/src/components/PasswordDialog.tsx` | Changes the own password |
| `apps/web/src/components/ReviewState.tsx` | Why a version may not run yet |
| `apps/web/src/components/TeamInput.tsx` | A team, with the ones that are there |
| `apps/web/src/components/LineChart.tsx` | Lines over time, with a table of the same numbers |
| `apps/web/src/components/chartScale.ts` | The grid and the paths of a chart |
| `apps/web/src/pages/SignInPage.tsx` | Sign in |
| `apps/web/src/pages/HistoryPage.tsx` | Query history |
| `apps/web/src/pages/jobs/JobsPage.tsx` | The list of jobs |
| `apps/web/src/pages/jobs/JobPage.tsx` | One job: how it is doing, and its buttons |
| `apps/web/src/pages/jobs/JobFacts.tsx` | Version, start, output, saved state in one row |
| `apps/web/src/pages/jobs/Versions.tsx` | The versions with their code |
| `apps/web/src/pages/jobs/Deployments.tsx` | Every time the job was started |
| `apps/web/src/pages/jobs/JobLog.tsx` | The log |
| `apps/web/src/pages/jobs/Metrics.tsx` | The charts of a job |
| `apps/web/src/pages/jobs/DeployDialog.tsx` | Which version, and from which state |
| `apps/web/src/pages/jobs/TestDialog.tsx` | Starts a test of a version |
| `apps/web/src/pages/jobs/Trials.tsx` | The tests of a job |
| `apps/web/src/pages/jobs/Difference.tsx` | The rows that two versions do not agree on |
| `apps/web/src/pages/jobs/SizeAdvice.tsx` | Is this job too small or too large |
| `apps/web/src/pages/jobs/JobFormPage.tsx` | The page to make a job or a version |
| `apps/web/src/pages/jobs/JobForm.tsx` | Its form |
| `apps/web/src/pages/jobs/NewOutput.tsx` | Makes a table for the results of a query |
| `apps/web/src/pages/jobs/useJob.ts` | One job, asked for again and again |
| `apps/web/src/pages/jobs/OutputSelect.tsx` | Chooses the table for the results |
| `apps/web/src/pages/functions/FunctionsPage.tsx` | The list of Python functions |
| `apps/web/src/pages/functions/FunctionFormPage.tsx` | The page to write or change one |
| `apps/web/src/pages/functions/FunctionForm.tsx` | Its form |
| `apps/web/src/pages/functions/TryPanel.tsx` | Calls it with some values |
| `apps/web/src/pages/functions/FunctionVersions.tsx` | Its older versions |
| `apps/web/src/pages/functions/useNames.ts` | The names that the SQL of a job can use |
| `apps/web/src/pages/tables/KeyPicker.tsx` | Chooses the key columns |
| `apps/web/src/pages/tables/TablesPage.tsx` | The list of tables |
| `apps/web/src/pages/tables/TableFormPage.tsx` | The page to add or change a table |
| `apps/web/src/pages/tables/TableForm.tsx` | Its form |
| `apps/web/src/pages/tables/ColumnsEditor.tsx` | The columns in that form |
| `apps/web/src/pages/tables/TopicPicker.tsx` | Chooses a topic and reads its messages |
| `apps/web/src/pages/tables/DatabasePicker.tsx` | Chooses a connection and one of its tables |
| `apps/web/src/pages/tables/TimeColumn.tsx` | The time column, and late messages |
| `apps/web/src/pages/tables/newTable.ts` | An empty table, and names from names of topics |
| `apps/web/src/pages/lake/LakePage.tsx` | The tables of the lake and their files |
| `apps/web/src/pages/lake/FilesDialog.tsx` | One table: what was done, and doing it now |
| `apps/web/src/pages/lake/work.ts` | The three kinds of work, in words |
| `apps/web/src/pages/worksheets/WorksheetsPage.tsx` | Puts the parts of the worksheet page together |
| `apps/web/src/pages/worksheets/TableTree.tsx` | Tables and columns at the left |
| `apps/web/src/pages/worksheets/SheetTabs.tsx` | Tabs: new, rename, delete |
| `apps/web/src/pages/worksheets/RunBar.tsx` | Run, stop, read from, free slots |
| `apps/web/src/pages/worksheets/Results.tsx` | The rows, and how the query is doing |
| `apps/web/src/pages/worksheets/csv.ts` | Saves the rows as CSV |
| `apps/web/src/pages/worksheets/useWorksheets.ts` | Loads and saves worksheets by itself |
| `apps/web/src/pages/worksheets/useQuery.ts` | Runs a query and asks for its rows |
| `apps/web/src/pages/connections/ConnectionsPage.tsx` | The list of connections |
| `apps/web/src/pages/connections/ConnectionDialog.tsx` | Adds or changes one |
| `apps/web/src/pages/connections/kinds.ts` | The databases that can be used |
| `apps/web/src/pages/batch/BatchJobsPage.tsx` | The list of batch jobs |
| `apps/web/src/pages/batch/BatchJobPage.tsx` | One batch job: its tasks, its runs, its buttons |
| `apps/web/src/pages/batch/BatchJobFormPage.tsx` | The page to make or change one |
| `apps/web/src/pages/batch/BatchJobForm.tsx` | Its form |
| `apps/web/src/pages/batch/ScheduleFields.tsx` | When it starts |
| `apps/web/src/pages/batch/schedule.ts` | Schedules to cron, and cron to words |
| `apps/web/src/pages/batch/TasksEditor.tsx` | The tasks in the form |
| `apps/web/src/pages/batch/TaskGraph.tsx` | The graph of the tasks |
| `apps/web/src/pages/batch/layout.ts` | Where each task stands in the graph |
| `apps/web/src/pages/batch/RunsTable.tsx` | The runs of a job |
| `apps/web/src/pages/batch/RunDialog.tsx` | Run now, or for past days |
| `apps/web/src/pages/batch/RunPage.tsx` | One run: its graph, and one task with SQL and log |
| `apps/web/src/pages/operations/OperationsPage.tsx` | Clusters, jobs with a problem, alerts |
| `apps/web/src/pages/operations/JobSizes.tsx` | Jobs that need another size |
| `apps/web/src/pages/operations/ReviewsPage.tsx` | What waits for an admin |
| `apps/web/src/pages/operations/diff.ts` | What is different between two texts |
| `apps/web/src/pages/operations/AuditPage.tsx` | The audit log |
| `apps/web/src/pages/operations/AlertChannelsPage.tsx` | Where alerts are sent |
| `apps/web/src/pages/people/PeoplePage.tsx` | The list of people |
| `apps/web/src/pages/people/PersonDialog.tsx` | Adds or changes one |
| `apps/web/src/pages/people/roles.ts` | The roles in words |
| `apps/web/src/styles/tokens.css` | Colors, fonts, spaces; light and dark |
| `apps/web/src/styles/base.css` | Basic elements, page header, focus |
| `apps/web/src/styles/shell.css` | The menu and the main area |
| `apps/web/src/styles/controls.css` | Buttons, fields, banners |
| `apps/web/src/styles/content.css` | Lists as tables |
| `apps/web/src/styles/badges.css` | Status badges |
| `apps/web/src/styles/states.css` | Loading and empty |
| `apps/web/src/styles/dialogs.css` | Dialogs |
| `apps/web/src/styles/sign-in.css` | The sign-in page |
| `apps/web/src/styles/tabs.css` | Tabs |
| `apps/web/src/styles/jobs.css` | The job pages |
| `apps/web/src/styles/trials.css` | Tests of versions, and advice |
| `apps/web/src/styles/worksheets.css` | The worksheet page |
| `apps/web/src/styles/tables.css` | The table pages |
| `apps/web/src/styles/batch.css` | The batch pages |
| `apps/web/src/styles/charts.css` | Charts |
| `apps/web/src/styles/operations.css` | Operations, reviews, audit log |
| `apps/web/src/styles/functions.css` | The page of a function |
| `apps/web/e2e/setup.ts` | Signs in, and starts with an empty platform |
| `apps/web/e2e/helpers.ts` | What several browser tests need |
| `apps/web/e2e/sign-in.spec.ts` | Sign in and out |
| `apps/web/e2e/tables.spec.ts` | Add, change and delete a table |
| `apps/web/e2e/worksheets.spec.ts` | Run, stop, limits, mistakes, saving |
| `apps/web/e2e/jobs.spec.ts` | From a worksheet to a job that is changed and goes back by itself |
| `apps/web/e2e/trials.spec.ts` | Test versions beside a job that runs; advice about its size |
| `apps/web/e2e/python.spec.ts` | A function in a job, and a whole job in Python |
| `apps/web/e2e/layout.spec.ts` | Phone width, dialogs with the keyboard |
| `apps/web/e2e/screenshots.spec.ts` | Takes the pictures of the docs |
| `apps/web/e2e/demo.spec.ts` | Does the steps of `docs/guides/demo.md`, and films them |
| `apps/web/e2e/demo.parts.ts` | The SQL of the demo, and what it presses again and again |
| `apps/web/e2e/demo.proof.ts` | The end of the demo: Flink's own page, and the files in Azure |
| `apps/web/e2e/azure.ts` | Asks Azure which files are in the storage |
| `apps/web/e2e/camera.ts` | The recorder of the demo: chapters, captions, pictures |
| `apps/web/e2e/connections.spec.ts` | Connect a database and query it |
| `apps/web/e2e/lake.spec.ts` | The files of a table are merged and cleaned |
| `apps/web/e2e/batch.spec.ts` | A batch job that fails, is repaired, and has a follower |
| `apps/web/e2e/copies.spec.ts` | A batch job copies a table into the lake, twice |
| `apps/web/e2e/operations.spec.ts` | Roles and reviews with three people; operations; channels |

## Infrastructure

| File | What it does |
|---|---|
| `infrastructure/README.md` | What each folder is for |
| `infrastructure/flink/Dockerfile` | One image for every Flink process: Flink, the connectors for Kafka, databases and Iceberg, S3 and Azure storage, Python |
| `infrastructure/flink/requirements.txt` | The Python packages in it, with checksums |
| `infrastructure/flink/shared.yaml` | Flink settings that are the same everywhere |
| `infrastructure/master/docker-compose.yml` | The master: ZooKeeper, a JobManager for each cluster, the SQL Gateways, the runner for Python, the web app, the API, Postgres and its backups |
| `infrastructure/master/catalog.yml` | The catalog of the lake, on the master too |
| `infrastructure/master/backup.sh` | Backs up the platform's database every day, and puts a backup back |
| `infrastructure/worker/docker-compose.yml` | A worker: a TaskManager for each cluster |

## The local cluster

| File | What it does |
|---|---|
| `infrastructure/non-prod/cluster.env` | Addresses, storage, sizes and the first admin of the local cluster |
| `infrastructure/non-prod/master-ports.yml` | Opens the master's ports on `127.0.0.1` |
| `infrastructure/non-prod/services.yml` | Object storage, Kafka with the sample orders, MySQL |
| `infrastructure/non-prod/sample-data/orders.sql` | The table `orders` for Flink SQL |
| `infrastructure/non-prod/sample-data/produce-orders.sh` | Writes made-up orders to Kafka all the time |
| `infrastructure/non-prod/sample-data/shop.sql` | The sample database: customers, and a table for daily results |
| `infrastructure/non-prod/scripts/cluster.sh` | Start, stop, scale, open a SQL prompt. `make` calls it |
| `infrastructure/non-prod/scripts/create-buckets.sh` | Creates the buckets for Flink's state and for the lake |

## Real machines

| File | What it does |
|---|---|
| `infrastructure/prod/cluster.env` | Images, storage and sizes there. Addresses and secrets come from GitHub |
| `infrastructure/prod/master.yml` | The master uses the network of its machine, and the identity that Azure gives it |
| `infrastructure/prod/worker.yml` | A worker uses the network of its machine |
| `infrastructure/prod/samples.yml` | Opens the sample Kafka and MySQL to the other machines, for the demo |
| `infrastructure/prod/scripts/deploy.sh` | Builds, sends the image to the workers and starts everything. `.github/workflows/deploy.yml` calls it |

## Tests

| File | What it does |
|---|---|
| `tests/cluster/conftest.py` | The three clusters, two healthy workers before each test, a streaming job with state |
| `tests/cluster/flink.py` | A small client for the JobManager and the SQL Gateway |
| `tests/cluster/http.py` | JSON over HTTP, and "wait until" |
| `tests/cluster/machines.py` | Start, stop and kill the local machines |
| `tests/cluster/platform.py` | The API, signed in as the admin |
| `tests/cluster/test_live_sql.py` | A live query reads Kafka and does not use the jobs cluster |
| `tests/cluster/test_backup.py` | A lost table comes back from a backup |
| `tests/cluster/test_recovery.py` | A job survives a killed worker and a killed JobManager |
| `tests/cluster/test_copies.py` | Copies of MySQL in the lake: one follows every change, one is replaced; files are merged meanwhile |
| `tests/cluster/test_scaling.py` | A third worker joins by itself |

## Scripts

| File | What it does |
|---|---|
| `scripts/check_structure.py` | File size, line length, and this list |
| `scripts/check_styles.py` | No unused CSS class or token; colors only in tokens.css |
| `scripts/demo_film.py` | Makes demo.mp4 from the recording: short waits, chapters |
| `scripts/build_book.mjs` | Makes the e-book from `docs/book`: draws the covers and pictures, and calls pandoc |
| `scripts/test-api.sh` | Runs the API's tests with a Postgres of their own |
