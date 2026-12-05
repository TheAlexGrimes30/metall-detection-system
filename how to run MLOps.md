# Запуск всего MLOps стека
docker-compose up -d

# Запуск только дообучения модели
docker-compose --profile ml-retraining up ml-retraining

# Доступ к сервисам
# Airflow:    http://localhost:8081
# MLflow:     http://localhost:5000
# Prometheus: http://localhost:9090
# Grafana:    http://localhost:3000 (admin/admin)