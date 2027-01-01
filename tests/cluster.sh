#!/usr/bin/env bash
#
# Essaie PackSmart sur le cluster installé par install.sh : site, HTTPS, droits,
# réseau, événements, pannes. Affiche une ligne par vérification.
#
#   bash tests/cluster.sh
#
# Les expéditions créées pendant l'essai sont annulées à la fin.
set -uo pipefail

PROFILE="${PROFILE:-packsmart-secure}"
PORT=18443
SITE="https://localhost:$PORT"
ECHECS=0
CREEES=""

k() {
    minikube -p "$PROFILE" kubectl -- "$@"
}

verifier() {    # description, valeur obtenue, valeur attendue
    if [ "$2" = "$3" ]; then
        printf '  OK      %s\n' "$1"
    else
        printf '  ECHEC   %s : obtenu « %s », attendu « %s »\n' "$1" "$2" "$3"
        ECHECS=$((ECHECS + 1))
    fi
}

code() {
    curl -sk -o /dev/null -w '%{http_code}' --max-time 15 "$@"
}

creer_expedition() {
    local reponse
    reponse="$(curl -sk --max-time 20 -X POST "$SITE/api/expeditions" -H 'Content-Type: application/json' \
        -d '{"depart":"China","destination":"France","taille":"M","poids_marchandise_kg":4,"transport":"rail"}')"
    sed -nE 's/.*"numero":([0-9]+).*/\1/p' <<< "$reponse"
}

# Attend (30 s au plus) qu'une expédition soit visible dans le suivi.
visible() {
    for _ in $(seq 30); do
        if curl -sk --max-time 5 "$SITE/api/suivi" | grep -q "\"numero\":$1,"; then
            echo oui
            return
        fi
        sleep 1
    done
    echo non
}

# Le pod « $1 » arrive-t-il à ouvrir une connexion vers « $2:$3 » ?
connexion() {
    if k exec "deployment/$1" -- python -c \
        "import socket; socket.create_connection(('$2', $3), timeout=4).close()" >/dev/null 2>&1; then
        echo oui
    else
        echo non
    fi
}

droit() {       # compte, verbe, ressource
    k auth can-i "$2" "$3" --as="system:serviceaccount:default:$1" 2>/dev/null | tr -d '\r'
}

redis_cli() {
    k exec deployment/redis -- redis-cli "$@" | tr -d '\r'
}

echo "Ouverture d'un accès au cluster"
k port-forward -n ingress-nginx service/ingress-nginx-controller "$PORT:443" 18080:80 >/dev/null 2>&1 &
ACCES=$!
trap 'kill $ACCES 2>/dev/null' EXIT
for _ in $(seq 30); do [ "$(code "$SITE/")" = 200 ] && break; sleep 1; done

echo
echo "1. Le site"
for page in / /packing /catalog /shipping /recommendation /tracking; do
    verifier "page $page" "$(code "$SITE$page")" 200
done
verifier "HTTP est renvoyé vers HTTPS" "$(code http://localhost:18080/)" 308
verifier "le certificat est celui créé par install.sh" \
    "$(openssl s_client -connect "localhost:$PORT" -servername localhost </dev/null 2>/dev/null |
        openssl x509 -noout -subject | tr -d ' \r')" "subject=CN=localhost"

echo "2. Les droits (RBAC)"
#         compte       verbe  ressource    attendu
while read -r compte verbe ressource attendu; do
    verifier "$compte, $verbe $ressource : $attendu" "$(droit "$compte" "$verbe" "$ressource")" "$attendu"
done <<'DROITS'
lecteur list pods yes
lecteur get pods/log yes
lecteur patch deployments no
lecteur get secrets no
deployeur patch deployments yes
deployeur get secrets no
deployeur delete pods no
shipping-sa list pods no
shipping-sa get secrets no
DROITS

echo "3. Le réseau"
while read -r source cible port attendu; do
    verifier "$source vers $cible : $attendu" "$(connexion "$source" "$cible" "$port")" "$attendu"
done <<'RESEAU'
shipping-service postgres-service 5432 oui
shipping-service redis-service 6379 oui
tracking-service redis-service 6379 oui
packing-service catalog-service 8000 oui
frontend-service postgres-service 5432 non
frontend-service redis-service 6379 non
tracking-service postgres-service 5432 non
recommendation-service catalog-service 8000 non
RESEAU

echo "4. Les événements"
numero="$(creer_expedition)"
CREEES="$CREEES $numero"
verifier "une expédition créée apparaît dans le suivi" "$(visible "$numero")" oui

echo "   Arrêt du Tracking Service..."
k scale deployment/tracking-service --replicas=0 >/dev/null
k wait --for=delete pod -l app=tracking-service --timeout=60s >/dev/null 2>&1
un="$(creer_expedition)"; deux="$(creer_expedition)"
CREEES="$CREEES $un $deux"
sleep 2
verifier "2 événements attendent dans Redis" "$(redis_cli LLEN packsmart:expeditions:a_traiter)" 2
k scale deployment/tracking-service --replicas=1 >/dev/null
k rollout status deployment/tracking-service --timeout=90s >/dev/null
verifier "ils sont traités au redémarrage" "$(visible "$un")$(visible "$deux")" ouioui

echo "   Arrêt de Redis..."
k scale deployment/redis --replicas=0 >/dev/null
k wait --for=delete pod -l app=redis --timeout=60s >/dev/null 2>&1
numero="$(creer_expedition)"
CREEES="$CREEES $numero"
verifier "on peut quand même créer une expédition" "$([ -n "$numero" ] && echo oui || echo non)" oui
k scale deployment/redis --replicas=1 >/dev/null
k rollout status deployment/redis --timeout=90s >/dev/null
k rollout status deployment/tracking-service --timeout=90s >/dev/null
verifier "l'événement gardé dans PostgreSQL est envoyé ensuite" "$(visible "$numero")" oui
verifier "le suivi n'a rien oublié" "$(visible "$un")" oui

echo "5. La panne d'une copie"
( for _ in $(seq 40); do code "$SITE/api/boxes"; echo; sleep 0.25; done ) > /tmp/packsmart_codes.$$ &
SUITE=$!
sleep 1
k delete "$(k get pods -l app=catalog-service -o name | head -1 | tr -d '\r')" --wait=false >/dev/null
wait $SUITE
verifier "40 demandes sur 40 réussies pendant la suppression d'un pod" \
    "$(grep -c '^200$' /tmp/packsmart_codes.$$)" 40
rm -f /tmp/packsmart_codes.$$

for numero in $CREEES; do
    code -X DELETE "$SITE/api/expeditions/$numero" >/dev/null
done

echo
if [ "$ECHECS" = 0 ]; then
    echo "Tout fonctionne."
else
    echo "$ECHECS vérification(s) en échec."
    exit 1
fi
