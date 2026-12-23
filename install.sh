#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PROFILE="${PROFILE:-packsmart-secure}"

k() {
    minikube -p "$PROFILE" kubectl -- "$@"
}

echo "1. Creation du cluster"
minikube start -p "$PROFILE" --driver=docker --cni=calico --cpus=2 --memory=3072
minikube -p "$PROFILE" addons enable ingress

echo "2. Configuration des identites"
k apply -f security/service-accounts.yaml
k apply -f security/frontend-service-account.yaml

echo "3. Configuration du Secret PostgreSQL"
if ! k get secret postgres-secret >/dev/null 2>&1; then
    k create secret generic postgres-secret \
        --from-literal=POSTGRES_DB=packsmart \
        --from-literal=POSTGRES_USER=packsmart \
        --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 24)"
fi

echo "4. Deploiement de PostgreSQL"
k apply -f database/postgres-pvc.yaml
k apply -f database/postgres-deployment.yaml
k apply -f database/postgres-service.yaml
k rollout status deployment/postgres --timeout=180s

echo "5. Initialisation de la base"
until k exec deployment/postgres -- pg_isready -U packsmart -d packsmart; do
    sleep 3
done

k exec -i deployment/postgres -- psql -U packsmart -d packsmart -v ON_ERROR_STOP=1 < database/init.sql

echo "6. Importation des donnees"
if [ "$(k exec deployment/postgres -- psql -U packsmart -d packsmart -tAc 'SELECT COUNT(*) FROM boxes')" = "0" ]; then
    k exec -i deployment/postgres -- psql -U packsmart -d packsmart -v ON_ERROR_STOP=1 -c "COPY boxes FROM STDIN WITH (FORMAT CSV, HEADER TRUE);" < catalog-service/catalog.csv
fi

if [ "$(k exec deployment/postgres -- psql -U packsmart -d packsmart -tAc 'SELECT COUNT(*) FROM shipping_rates')" = "0" ]; then
    grep -v '^[[:space:]]*$' shipping-service/shipping_rates.csv | k exec -i deployment/postgres -- psql -U packsmart -d packsmart -v ON_ERROR_STOP=1 -c "COPY shipping_rates (origin, destination, mode, rate_eur, billing_unit, fixed_fee_eur, min_days, max_days) FROM STDIN WITH (FORMAT CSV, HEADER TRUE);"
fi

echo "7. Configuration de la securite reseau"
for file in security/*network-polic*.yaml; do
    k apply -f "$file"
done

echo "8. Deploiement des microservices"
k apply -f kubernetes/

for service in packsmart catalog-service shipping-service recommendation-service frontend-service; do
    k rollout status deployment/"$service" --timeout=180s
done

echo "Installation terminee"
k get pods,services,ingress
