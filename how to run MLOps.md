# Запуск Offline MLOps

Выполните из корня репозитория в PowerShell при запущенном Docker Desktop.

```powershell
docker compose --env-file .env -f ml-pipeline/mlops/compose.offline.yaml up -d --build --wait
```

Для повторного запуска используйте `--no-build --pull never` вместо `--build`.
Если порт Prometheus `9090` занят, добавьте `OFFLINE_PROMETHEUS_PORT=19090`
в корневой `.env` или выполните `$env:OFFLINE_PROMETHEUS_PORT = '19090'`
в том же окне PowerShell перед запуском.
Откройте Airflow на http://localhost:8081 и вручную запустите DAG
`gc10_training`. Для набора `datasets/GC10-DET` задайте `dataset=GC10-DET`.

Подготовка датасета, вход в Airflow, список компонентов и команды проверки
описаны в [руководстве ML Pipeline](ml-pipeline/README.md#offline-mlops).
