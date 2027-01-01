#!/usr/bin/env bash
#
# Installe PackSmart sur un cluster Minikube neuf.
#
#   ./install.sh                    utilise les images publiées sur Docker Hub
#   IMAGES=locales ./install.sh     construit les images à partir du code
#
set -euo pipefail

cd "$(dirname "$0")"

PROFILE="${PROFILE:-packsmart-secure}"
IMAGES="${IMAGES:-hub}"

k() {
    minikube -p "$PROFILE" kubectl -- "$@"
}

# Crée un Secret seulement s'il n'existe pas : relancer le script ne change pas les mots de passe.
creer_secret() {
    if ! k get secret "$1" >/dev/null 2>&1; then
        k create secret generic "$@"
    fi
}

sql() {
    k exec -i deployment/postgres -- psql -U packsmart -d packsmart -v ON_ERROR_STOP=1 "$@"
}

echo "1. Creation du cluster"
minikube start -p "$PROFILE" --driver=docker --cni=calico --cpus=2 --memory=3072
minikube -p "$PROFILE" addons enable ingress
minikube -p "$PROFILE" addons enable metrics-server

if [ "$IMAGES" = "locales" ]; then
    echo "   Construction des images a partir du code"
    for service in packing catalog shipping recommendation tracking frontend; do
        minikube -p "$PROFILE" image build -t "mehdielg/packsmart-$service:3.0" "$service-service"
    done
fi

echo "2. Identites et droits (RBAC)"
k apply -f security/service-accounts.yaml
k apply -f security/rbac.yaml

echo "3. Mots de passe et certificat HTTPS"
creer_secret postgres-secret \
    --from-literal=POSTGRES_DB=packsmart \
    --from-literal=POSTGRES_USER=packsmart \
    --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 24)"
creer_secret redis-secret \
    --from-literal=REDIS_PASSWORD="$(openssl rand -hex 24)"

if ! k get secret packsmart-tls >/dev/null 2>&1; then
    # Certificat auto-signé : le navigateur affichera un avertissement, c'est normal.
    # MSYS_NO_PATHCONV : sans lui, Git Bash (Windows) prend « /CN=localhost » pour un chemin.
    certificat="$(mktemp -d)"
    (
        cd "$certificat"
        MSYS_NO_PATHCONV=1 openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
            -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
            -keyout tls.key -out tls.crt 2>/dev/null
        k create secret tls packsmart-tls --cert=tls.crt --key=tls.key
    )
    rm -rf "$certificat"
fi

echo "4. PostgreSQL et Redis"
k apply -f database/postgres-pvc.yaml -f database/postgres-deployment.yaml -f database/postgres-service.yaml
k apply -f database/redis-pvc.yaml -f database/redis-deployment.yaml -f database/redis-service.yaml
k rollout status deployment/postgres --timeout=300s
k rollout status deployment/redis --timeout=300s

echo "5. Initialisation de la base"
sql < database/init.sql

if [ "$(sql -tAc 'SELECT COUNT(*) FROM boxes')" = "0" ]; then
    sql -c "COPY boxes FROM STDIN WITH (FORMAT CSV, HEADER TRUE);" < catalog-service/catalog.csv
fi

if [ "$(sql -tAc 'SELECT COUNT(*) FROM shipping_rates')" = "0" ]; then
    sql -c "COPY shipping_rates (origin, destination, mode, rate_eur, billing_unit, fixed_fee_eur, min_days, max_days) FROM STDIN WITH (FORMAT CSV, HEADER TRUE);" < shipping-service/shipping_rates.csv
fi

echo "6. Regles reseau"
k apply -f security/network-policies.yaml

echo "7. Microservices"
k apply -f kubernetes/

for service in packing catalog shipping recommendation tracking frontend; do
    k rollout status deployment/"$service-service" --timeout=300s
done

k get pods,services,ingress

echo
echo "Installation terminee. Dans un autre terminal :"
echo "    minikube -p $PROFILE tunnel"
echo "puis ouvrir https://localhost/"
