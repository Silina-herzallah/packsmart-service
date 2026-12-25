# PackSmart | Smart Logistics Platform

Projet de programmation distribuée — Master 1 MLSD
Université Paris Cité

**Auteurs : Silina Herzallah & Mehdi El Gourche**

## Présentation

PackSmart est une application distribuée d'aide à la décision
logistique permettant de calculer les caractéristiques d'un colis,
de consulter un catalogue d'emballages, de simuler des expéditions
et de comparer différentes solutions de transport.

L'objectif est de faciliter la prise de décision en fonction
du coût et du délai de livraison.

## Fonctionnalités

- Calcul du volume et du poids volumétrique.
- Catalogue d'emballages avec filtres par prix et capacité.
- Simulation des coûts et délais de transport.
- Comparaison des transports aérien, maritime, ferroviaire et routier.
- Recommandation selon trois stratégies : économique, express et équilibrée.
- Interface web responsive.

Les tarifs de transport sont fictifs et utilisés à des fins pédagogiques.

## Architecture distribuée

```mermaid
flowchart TD
    U[Utilisateur] --> G[NGINX Ingress]
    G --> F[Frontend Service]
    F --> P[Packing Service]
    F --> C[Catalog Service]
    F --> S[Shipping Service]
    F --> R[Recommendation Service]
    P --> C
    R --> S
    S --> C
    C --> DB[(PostgreSQL)]
    S --> DB
    DB --- PVC[Persistent Volume Claim]
```

L'application repose sur cinq services indépendants communiquant
via des API REST au sein d'un cluster Kubernetes.

## Microservices

| Service | Responsabilité |
|---|---|
| Frontend | Interface utilisateur et communication avec les API |
| Packing | Calculs logistiques |
| Catalog | Gestion et consultation des emballages |
| Shipping | Simulation des coûts et délais de transport |
| Recommendation | Classement et recommandation des offres |
| PostgreSQL | Stockage persistant des données |

## Technologies utilisées

- Python: développement de la logique métier des microservices.
- FastAPI: création des API REST permettant la communication entre les services.
- Uvicorn: exécution des applications FastAPI.
- HTTPX: envoi des requêtes HTTP du frontend vers les microservices métier.
- HTML, CSS et JavaScript: création, mise en forme et interactivité de l’interface utilisateur.
- Jinja2: génération des pages HTML à partir de modèles réutilisables.
- Docker et Docker Hub: conteneurisation des services et publication de leurs images.
- Kubernetes et Minikube: déploiement, orchestration et gestion des microservices dans un cluster local.
- NGINX Ingress: création d’un point d’entrée unique vers l’application PackSmart.
- PostgreSQL: stockage persistant du catalogue des cartons et des tarifs de transport.
- Calico: contrôle et sécurisation des communications réseau entre les services.
- Git et GitHub: gestion des versions du code source, sauvegarde et partage du projet.

## Sécurisation

Plusieurs mécanismes de sécurité ont été mis en place :

- Service Accounts dédiés à chaque composant.
- Principe du moindre privilège avec Kubernetes RBAC.
- Désactivation du montage automatique des tokens.
- Network Policies appliquées avec Calico.
- Isolation réseau de PostgreSQL.
- Stockage des identifiants dans un Kubernetes Secret.
- Exécution des services applicatifs avec un utilisateur non-root.
- Désactivation de l'élévation des privilèges.
- Suppression des Linux capabilities.
- Profil seccomp RuntimeDefault.

La base PostgreSQL est accessible uniquement aux services
Catalog et Shipping selon les règles réseau configurées.

## Installation

### Prérequis

- Git
- Docker Desktop ou Docker Engine
- Minikube
- Bash
- OpenSSL
- Connexion Internet

### Cloner le projet

```bash
git clone https://github.com/Silina-herzallah/packsmart-service.git
cd packsmart-service
```

### Déployer l'application

Démarrer Docker puis exécuter :

```bash
chmod +x install.sh
./install.sh
```

Le script automatise la création du cluster, la configuration
des identités, la création du Secret PostgreSQL, l'initialisation
de la base, les règles réseau et le déploiement des services.

### Accéder à l'application

Dans un terminal séparé :

```bash
minikube -p packsmart-secure tunnel
```

Ouvrir ensuite :

http://127.0.0.1/

### Vérifier le déploiement

```bash
minikube -p packsmart-secure kubectl -- get pods
minikube -p packsmart-secure kubectl -- get services
minikube -p packsmart-secure kubectl -- get ingress
```

## Structure du projet

```text
packsmart-service/
├── catalog-service/
├── shipping-service/
├── recommendation-service/
├── frontend-service/
├── database/
├── kubernetes/
├── security/
├── install.sh
└── README.md
```

Le Packing Service historique est situé à la racine du dépôt.

## Images Docker Hub

- silinah/packsmart-api:2.0
- silinah/packsmart-catalog:2.0
- silinah/packsmart-shipping:2.0
- silinah/packsmart-recommendation:1.0
- silinah/packsmart-frontend:1.0

## Exemple de simulation

Expédition Chine - France, carton M, marchandise de 4 kg.

| Transport | Fret estimé | Délai |
|---|---:|---|
| Maritime | 27,70 EUR | 35 à 50 jours |
| Ferroviaire | 33,50 EUR | 18 à 25 jours |
| Aérien | 44,75 EUR | 7 à 12 jours |

La stratégie économique recommande le transport maritime,
la stratégie express recommande le transport aérien et
la stratégie équilibrée recommande le transport ferroviaire.

## Limites et perspectives

- Tarifs de transport simulés.
- Nombre limité de destinations.
- Absence d'intégration avec des transporteurs réels.
- Taxes et droits de douane non intégrés aux estimations.
- Déploiement cloud envisageable.
- Possibilité de renforcer la sécurité avec TLS et mTLS.

Le déploiement local a été validé sur Minikube.
Le script d'installation a également été validé sur un cluster vierge (packsmart-test), avec six pods opérationnels et une simulation de recommandation réussie.

## Auteurs

Silina Herzallah & Mehdi El Gourche

Master 1 MLSD — Université Paris Cité
