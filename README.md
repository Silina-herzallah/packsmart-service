# PackSmart | Smart Logistics Platform

Projet de programmation distribuée — Master 1 MLSD
Université Paris Cité

**Auteurs : Silina Herzallah & Mehdi El Gourche**

## Présentation

PackSmart est une application distribuée d'aide à la décision
logistique. Elle calcule les caractéristiques d'un colis, propose un
emballage, compare les transports, recommande une offre, puis
enregistre l'expédition et la suit.

Les tarifs de transport sont fictifs et utilisés à des fins pédagogiques.

## Fonctionnalités

- Calcul du volume et du poids volumétrique, et choix d'un carton où l'objet rentre.
- Catalogue d'emballages avec filtres par prix et capacité.
- Simulation des coûts et délais de transport (aérien, maritime, ferroviaire, routier).
- Recommandation selon trois stratégies : économique, express et équilibrée.
- Enregistrement et annulation d'une expédition.
- Suivi des expéditions : dates d'arrivée prévues et statistiques par transport.
- Interface web utilisable sur ordinateur et sur téléphone.

## Architecture distribuée

```mermaid
flowchart TD
    U[Navigateur] -->|HTTPS| G[NGINX Ingress]
    G --> F[Frontend Service]
    F --> P[Packing Service]
    F --> C[Catalog Service]
    F --> S[Shipping Service]
    F --> R[Recommendation Service]
    F --> T[Tracking Service]
    P --> C
    R --> S
    S --> C
    C --> DB[(PostgreSQL)]
    S --> DB
    S -.->|événements| Q[(Redis)]
    Q -.->|événements| T
```

Les traits pleins sont des appels REST : celui qui appelle attend la
réponse. Les pointillés sont des événements : le Shipping Service les
dépose dans Redis et n'attend pas le Tracking Service.

| Service | Responsabilité | Dépend de |
|---|---|---|
| Frontend | Site web, transmet les demandes aux services | tous les services |
| Packing | Volume, poids volumétrique, choix du carton | Catalog |
| Catalog | Catalogue des emballages | PostgreSQL |
| Shipping | Simulation des transports, enregistrement des expéditions | Catalog, PostgreSQL, Redis |
| Recommendation | Classement des offres | Shipping |
| Tracking | Suivi et statistiques des expéditions | Redis |

## Communication par événements

Quand une expédition est créée ou annulée, le Shipping Service publie
un événement dans une liste Redis :

```json
{
  "id": "0b8f4c1e-...",
  "type": "expedition_creee",
  "version": 1,
  "date": "2027-01-02T10:00:00+00:00",
  "expedition": { "numero": 12, "depart": "China", "destination": "France", "transport": "rail", "fret_eur": 33.5 }
}
```

Le Tracking Service lit ces événements et construit sa propre vue des
expéditions. Il ne lit jamais la base du Shipping Service.

Aucun événement n'est perdu, même en cas de panne :

- **Redis est arrêté.** L'événement est d'abord écrit dans la table
  `outbox` de PostgreSQL, dans la même transaction que l'expédition.
  Il est envoyé à Redis dès que Redis revient.
- **Le Tracking Service est arrêté.** Les événements attendent dans la
  liste `packsmart:expeditions:a_traiter`.
- **Il s'arrête pendant un traitement.** L'événement est resté dans la
  liste `packsmart:expeditions:en_cours` : il est repris au redémarrage.
  Il peut alors être traité deux fois, sans effet sur le résultat.
- **Un message est illisible.** Il est mis de côté dans
  `packsmart:expeditions:rejetes` et ne bloque pas les suivants.

Pour le voir soi-même, arrêter le Tracking Service, créer une
expédition sur le site, puis compter les événements en attente :

```bash
minikube -p packsmart-secure kubectl -- scale deployment/tracking-service --replicas=0
minikube -p packsmart-secure kubectl -- exec deployment/redis -- redis-cli LLEN packsmart:expeditions:a_traiter
minikube -p packsmart-secure kubectl -- scale deployment/tracking-service --replicas=1
```

## Technologies utilisées

- Python, FastAPI et Uvicorn : microservices et API REST (GET, POST, DELETE).
- HTTPX : envoi des requêtes du frontend vers les services.
- HTML, CSS, JavaScript et Jinja2 : interface web, avec un modèle de page commun.
- PostgreSQL : catalogue, tarifs, expéditions.
- Redis : transport des événements et vue du Tracking Service.
- Docker et Docker Hub : une image par service.
- Kubernetes et Minikube : déploiement dans un cluster local.
- NGINX Ingress : point d'entrée unique, en HTTPS.
- Calico : application des règles réseau.
- Pytest : tests automatiques.

## Sécurisation

- **HTTPS** à l'entrée du cluster. Les demandes en HTTP sont renvoyées vers HTTPS.
- **RBAC** : deux rôles pour intervenir sur le cluster, et aucun droit pour les microservices.

  | Compte | Voir les pods et les journaux | Mettre à jour un service | Lire les Secrets |
  |---|---|---|---|
  | `lecteur` | oui | non | non |
  | `deployeur` | oui | oui | non |
  | `shipping-sa`, `catalog-sa`... | non | non | non |

- **Règles réseau** : tout est bloqué par défaut, chaque règle ouvre un seul passage.
  PostgreSQL n'est joignable que par Catalog et Shipping, Redis que par Shipping et Tracking.
- **Secrets** : les mots de passe sont tirés au hasard à l'installation, jamais écrits dans le dépôt.
- **Conteneurs** : aucun ne tourne en administrateur, aucun ne peut augmenter ses droits
  (`runAsNonRoot`, capacités Linux retirées, profil seccomp `RuntimeDefault`).

Agir avec un compte limité, par exemple le `lecteur` :

```bash
minikube -p packsmart-secure kubectl -- get pods --as=system:serviceaccount:default:lecteur
minikube -p packsmart-secure kubectl -- get secrets --as=system:serviceaccount:default:lecteur
```

La première commande affiche les pods, la seconde est refusée.

## Pannes et montée en charge

- Les services tournent en deux copies, sauf le Tracking Service, qui traite
  les événements un par un dans l'ordre.
- Kubernetes vérifie chaque copie : il redémarre celle qui ne répond plus
  (`/health`) et n'envoie rien à celle qui n'est pas prête (`/ready`).
- Le Shipping Service passe automatiquement de 2 à 5 copies quand le
  processeur est chargé (`kubernetes/autoscaling.yaml`).

## Installation

### Prérequis

- Git, Bash et OpenSSL (fournis avec Git sous Windows)
- Docker Desktop ou Docker Engine, démarré
- Minikube
- Connexion Internet

### Déployer l'application

```bash
git clone https://github.com/Silina-herzallah/packsmart-service.git
cd packsmart-service
bash install.sh
```

Le script crée le cluster, les comptes et leurs droits, les mots de
passe, le certificat, la base, les règles réseau et les services.
Il peut être relancé sans risque.

Pour construire les images à partir du code au lieu de les télécharger :

```bash
IMAGES=locales bash install.sh
```

### Accéder à l'application

Dans un autre terminal, à laisser ouvert :

```bash
minikube -p packsmart-secure tunnel
```

Sous Mac et Linux, le mot de passe de l'ordinateur est demandé : les
ports 80 et 443 sont réservés.

Ouvrir ensuite **https://localhost/**. Le certificat est créé par
`install.sh`, sans autorité reconnue : le navigateur affiche un
avertissement, il faut choisir de continuer.

### Repartir de zéro

```bash
minikube delete -p packsmart-secure
```

## Tests

Les calculs, le classement des offres et le traitement des événements :

```bash
pip install -r tests/requirements.txt
pytest tests
```

Le cluster installé (site, HTTPS, droits, réseau, événements, pannes) :

```bash
bash tests/cluster.sh
```

## Structure du projet

```text
packsmart-service/
├── packing-service/
├── catalog-service/
├── shipping-service/
├── recommendation-service/
├── tracking-service/
├── frontend-service/
├── database/               PostgreSQL et Redis
├── kubernetes/             services, Ingress, montée en charge
├── security/               comptes, rôles RBAC, règles réseau
├── tests/
├── install.sh
└── README.md
```

## Images Docker Hub

- mehdielg/packsmart-packing:3.0
- mehdielg/packsmart-catalog:3.0
- mehdielg/packsmart-shipping:3.0
- mehdielg/packsmart-recommendation:3.0
- mehdielg/packsmart-tracking:3.0
- mehdielg/packsmart-frontend:3.0

Elles fonctionnent sur les processeurs Intel/AMD et ARM (Mac à puce Apple).

## Exemple de simulation

Expédition Chine - France, carton M, marchandise de 4 kg.

| Transport | Fret estimé | Délai | Score équilibré |
|---|---:|---|---:|
| Maritime | 27,70 EUR | 35 à 50 jours | 50/100 |
| Ferroviaire | 33,50 EUR | 18 à 25 jours | 65,89/100 |
| Aérien | 44,75 EUR | 7 à 12 jours | 50/100 |

La stratégie économique recommande le transport maritime,
la stratégie express recommande le transport aérien et
la stratégie équilibrée recommande le transport ferroviaire.

Le score compare chaque offre à la moins chère et à la plus rapide, à
poids égal. Avec deux offres seulement, chacune obtient 50/100 : on
retient alors celle qui fait gagner le plus en proportion. Exemple
États-Unis - France : l'avion divise le délai par 4 pour un prix
multiplié par 1,7, il est donc recommandé.

## Limites et perspectives

- Tarifs de transport simulés, nombre limité de trajets.
- Taxes et droits de douane non calculés : l'incoterm indique seulement qui paie le fret.
- Communications internes en HTTP : un service mesh (Istio) ajouterait le chiffrement mTLS.
- Certificat auto-signé, suffisant en local.
- Pas de comptes utilisateurs : tout visiteur voit toutes les expéditions.
- Déploiement cloud envisageable.
