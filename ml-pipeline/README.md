# ML pipeline

Каталог содержит ноутбуки обучения моделей и отдельный MLOps-контур для
подготовки GC10-DET, запуска обучения, учёта экспериментов и публикации весов.

## Каталоги

| Каталог | Назначение |
|---|---|
| `yolo/` | Обучение и оценка YOLO26 на GC10-DET |
| `faster_rcnn/` | Обучение и оценка Faster R-CNN на GC10-DET |
| `mlops/` | Offline/online Compose, Airflow DAG, интеграции MLflow, DVC и Prometheus, API инференса |

## Offline MLOps

Команды выполняются из корня репозитория. Подготовьте `.env` с переменной
`DATASET_DIR`, указывающей на каталог, внутри которого лежит папка датасета.
Скрипт из корня репозитория скачивает GC10-DET в `datasets/GC10-DET` и
записывает путь `datasets/` в `.env`:

```powershell
py -m pip install kagglehub
py scripts/download_gc10_dataset.py
```

Для первого запуска и после изменений Dockerfile, Python-зависимостей, DAG
или кода пайплайна соберите образ и запустите стек:

```powershell
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml up -d --build --wait
```

Для повторного запуска используйте локальные образы. Эта команда подходит
и без интернета, если все образы уже доступны в Docker:

```powershell
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml up -d --no-build --pull never --wait
```

В Airflow откройте `http://localhost:8081` и запустите DAG `gc10_training`.
Для локального набора укажите `dataset=GC10-DET`, затем выберите модель,
число эпох и режим обучения. Пустое поле `dataset` включает загрузку через
KaggleHub внутри контейнера. Войдите под логином `admin`. Сгенерированный
пароль выводится в логах при первом запуске и хранится в томе Airflow.
Посмотреть его после запуска можно командой:

```powershell
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml exec airflow cat /opt/airflow/state/simple_auth_manager_passwords.json.generated
```

| Компонент | Адрес | Роль |
|---|---|---|
| Airflow | http://localhost:8081 | Запуск и мониторинг DAG |
| DVC | Том `dvc_store` | Версии снимков датасета и возможность восстановить тот же набор для обучения |
| MLflow | http://localhost:5000 | Параметры, метрики, отчёты и артефакты моделей |
| Prometheus | http://localhost:9090 | Сбор метрик этапов пайплайна |
| Pushgateway | http://localhost:9091 | Приём метрик от одноразовых задач обучения |
| Grafana | http://localhost:3000 | Дашборд GC10-DET Offline; начальный вход `admin` / `admin` |

Airflow запускается в standalone-режиме с LocalExecutor. MLflow хранит записи
экспериментов в SQLite, а опубликованные модели лежат в `runs/model-store/`.
Остановите старые MLOps-сервисы из корневого Compose, если они занимают порты
offline-стека. Если `9090` занят другим приложением, задайте в `.env`
`OFFLINE_PROMETHEUS_PORT=19090`. Тогда Prometheus откроется на
http://localhost:19090.

Для просмотра состояния и логов:

```powershell
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml ps
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml logs -f
```

Остановить контейнеры, сохранив данные в volumes:

```powershell
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml down
```

Подробное описание обучения, DVC, публикации моделей и online API находится в
[`mlops/README.md`](mlops/README.md).
