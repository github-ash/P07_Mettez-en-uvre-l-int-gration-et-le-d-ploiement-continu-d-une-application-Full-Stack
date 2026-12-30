<p align="center">
   <img src="./front/src/favicon.png" width="192px" />
</p>

# MicroCRM (P7 - Développeur Full-Stack - Java et Angular - Mettez en œuvre l'intégration et le déploiement continu d'une application Full-Stack)

MicroCRM est une application de démonstration basique ayant pour être objectif de servir de socle pour le module "P7 - Développeur Full-Stack".

L'application MicroCRM est une implémentation simplifiée d'un ["CRM" (Customer Relationship Management)](https://fr.wikipedia.org/wiki/Gestion_de_la_relation_client). Les fonctionnalités sont limitées à la création, édition et la visualisations des individus liés à des organisations.

![Page d'accueil](./misc/screenshots/screenshot_1.png)
![Édition de la fiche d'un individu](./misc/screenshots/screenshot_2.png)

## Code source

### Organisation

Ce [monorepo](https://en.wikipedia.org/wiki/Monorepo) contient les 2 composantes du projet "MicroCRM":

- La partie serveur (ou "backend"), en Java SpringBoot 3;
- La partie cliente (ou "frontend"), en Angular 17.

### Démarrer avec les sources

#### Serveur

##### Dépendances

- [OpenJDK 17](https://openjdk.org/)

##### Procédure

1. Se positionner dans le répertoire `back` avec une invite de commande:

   ```shell
   cd back
   ```

2. Construire le JAR:

   ```shell
   # Sur Linux
   sh ./gradlew build

   # Sur Windows
   gradlew.bat build
   ```

3. Démarrer le service:

   ```shell
   java -jar build/libs/microcrm-0.0.1-SNAPSHOT.jar
   ```

L'API est disponible à l'adresse http://localhost:8080/api.

#### Client

##### Dépendances

- [Node.js 20 avec npm](https://angular.dev/reference/versions)

##### Procédure

1. Se positionner dans le répertoire `front` avec une invite de commande:

   ```shell
   cd front
   ```

2. (La première fois seulement) Installer les dépendances NodeJS:

   ```shell
   npm ci
   ```

3. Démarrer le service de développement:

   ```shell
   npm start
   ```

Ouvrir http://localhost:4200. Angular relaie les appels `/api` vers le back-end
démarré sur le port 8080.

### Exécution des tests

#### Client

**Dépendances**

- Google Chrome ou Chromium

Dans votre terminal:

```shell
cd front
CHROME_BIN=/chemin/vers/chrome npm test -- --watch=false --browsers=ChromeHeadless --code-coverage
```

#### Serveur

Dans votre terminal:

```shell
cd back
sh ./gradlew build jacocoTestReport
```

Sur Windows, utiliser `.\gradlew.bat build jacocoTestReport` et définir
`$env:CHROME_BIN` avant de lancer `npm.cmd test` avec les mêmes options.
Les rapports locaux se trouvent dans `back/build/` et `front/coverage/microcrm/`.

### Démarrer avec Docker Compose

Avec Docker Desktop démarré et Compose V2, depuis la racine :

```shell
docker compose config --quiet
docker compose up --build --detach
docker compose ps
```

Ouvrir http://127.0.0.1:8080. Le front et l'API partagent la même origine.
Le back n'est pas publié sur l'hôte. Si le port hôte est occupé, définir
`CRM_PORT` avant le démarrage. Pour le port par défaut :

```shell
curl -fsS http://127.0.0.1:8080/api/persons
bash scripts/smoke-compose.sh
docker compose logs --tail=100
docker compose down
```

Le smoke test requiert Bash, `curl` et `jq`. Avec un port différent, passer
l'URL au script. Sur Windows PowerShell, utiliser `curl.exe` pour les requêtes.
Le tout-en-un historique est remplacé par les deux services Compose.

### Configurer GitHub Actions et SonarQube Cloud

1. Importer le dépôt GitHub autorisé dans SonarQube Cloud (`sonarcloud.io`).
   Choisir **GitHub Actions** comme méthode d'analyse et désactiver l'analyse
   automatique. Utiliser un projet unique pour Java et Angular ; vérifier que
   l'offre choisie prend en charge les analyses de PR nécessaires.
2. Dans l'organisation SonarQube Cloud, activer **Secretless analysis for
   GitHub Actions**. Dans **Settings → Secrets and variables → Actions**
   du dépôt GitHub, renseigner les variables `SONAR_ORGANIZATION` et
   `SONAR_PROJECT_KEY`. Aucun secret Sonar permanent n'est nécessaire :
   l'action d'authentification échange l'identité OIDC du job contre un jeton
   temporaire limité au projet, transmis uniquement à l'étape d'analyse.
   Ce réglage s'applique aux projets GitHub liés de l'organisation ; tout
   workflow de leur dépôt peut demander un jeton d'analyse. Limiter les droits
   d'écriture sur ces dépôts.
3. Dans **Actions**, ouvrir **CI et publication Orion**. Examiner les jobs
   **Builds, tests et qualité** et **Images et démarrage Compose**, puis
   télécharger `rapports-tests-et-audit`. Sur une PR externe ou Dependabot,
   les contrôles sans secrets restent actifs ; un mainteneur doit assurer la
   revue avant fusion. Sur `main`, une configuration Sonar manquante ou une
   Quality Gate non validée fait échouer le contrôle.
4. Protéger `main` avec une PR relue et les deux jobs de CI requis, une fois
   les premiers résultats disponibles. Le workflow peut être rejoué depuis
   **Actions**. Le déclenchement manuel et le cron ne publient pas d'images.

### Déployer les images publiées et revenir en arrière

Un push sur `main` publie sur GHCR les **images déjà testées**, après réussite
des deux jobs de CI. Un dernier job télécharge ces images depuis GHCR,
les démarre avec Compose et rejoue le smoke test. Le résumé du job de publication affiche les références
`ghcr.io/<propriétaire>/<dépôt>/<service>:<sha>`. Copier celles du même run.
Pour un registre privé, effectuer `docker login ghcr.io` avec un accès de
lecture. Depuis la racine du dépôt (Bash) :

```shell
export FRONT_IMAGE='ghcr.io/exemple/orion/front:sha'
export BACK_IMAGE='ghcr.io/exemple/orion/back:sha'
docker compose pull
docker compose up --detach --no-build
bash scripts/smoke-compose.sh
```

Remplacer les exemples de références complets par les valeurs du résumé.
En PowerShell, utiliser `$env:FRONT_IMAGE = '…'` et `$env:BACK_IMAGE = '…'`.
Pour revenir en arrière, reprendre les deux références du dernier run validé
et répéter la procédure. Ne pas sélectionner un tag issu d'un run dont une
seule image a été publiée. La publication ne déploie pas de machine cible.

### Observer les journaux avec ELK (démonstration locale)

L'overlay optionnel `compose.monitoring.yml` ajoute Elasticsearch, Logstash et
Kibana au Compose habituel. Prévoir au moins 4 Go de mémoire disponibles pour
la stack, en plus de l'application. Les ports Kibana 5601 et GELF UDP 12201
écoutent uniquement sur la boucle locale ; Elasticsearch n'est pas publié.
Les variables `ORION_KIBANA_PORT` et `ORION_GELF_PORT` changent ces ports,
et `CRM_PORT` celui de l'application. Exemple avec un port applicatif libre :

```powershell
$env:CRM_PORT = '18080'
docker compose -f docker-compose.yml -f compose.monitoring.yml config --quiet
docker compose -f docker-compose.yml -f compose.monitoring.yml up -d --build
docker compose -f docker-compose.yml -f compose.monitoring.yml ps
```

Ouvrir http://127.0.0.1:5601, puis **Stack Management → Data Views → Create
data view** : motif `orion-logs-*`, champ temporel `@timestamp`. Générer des
requêtes sur http://127.0.0.1:18080 puis, dans **Discover**, sélectionner cette
vue et une période incluant les dernières minutes. Vérifier la présence de
journaux des deux services et rechercher `orion.http.status` pour les accès
HTTP. Les champs `orion.http.status` et `orion.http.duration` correspondent au
code HTTP et à la durée en secondes ; les messages applicatifs ne contiennent
pas nécessairement ces champs.

Dans **Visualize Library → Lens**, créer et enregistrer :

1. **Volumétrie et pics** : filtrer `orion.http.status: *`, axe horizontal
   histogramme de `@timestamp` par minute, axe vertical `Count`.
2. **Erreurs serveur** : même axe, filtre `orion.http.status >= 500` et
   `orion.http.status < 600`, puis `Count`. Pour le taux 5xx, ajouter une
   formule Lens `count(kql='orion.http.status >= 500 and orion.http.status < 600') / count()`
   sur les seuls événements ayant un statut ; afficher en pourcentage.
3. **Latence** : même axe et filtre de statut, agrégation percentile 95 de
   `orion.http.duration` (secondes).

Ajouter ces visualisations à un tableau de bord. Pour distinguer une absence
de trafic d'une panne de collecte, générer régulièrement une requête synthétique
et vérifier l'arrivée d'un événement récent dans Discover, ainsi que l'état
de Logstash et d'Elasticsearch. Une alerte externe de disponibilité reste
nécessaire : cette démonstration ne configure pas d'alerte automatique.

Le démarrage de l'application avec cet overlay attend que le pipeline Logstash
soit disponible ; cela ne garantit pas la livraison ultérieure. Les logs
d'accès Caddy excluent requête, IP cliente, URL et en-têtes ; les logs Spring
peuvent néanmoins contenir des données sensibles. Utiliser uniquement des
données fictives. Elasticsearch et Kibana sont **sans authentification ni
TLS** ici : ne pas exposer cette stack ou l'utiliser en production. GELF utilise
UDP, sans accusé de réception ni garantie de livraison ; les comptes et taux
sont indicatifs, et des logs peuvent être perdus au démarrage ou en cas de
panne. Aucun effacement automatique des index n'est configuré : surveiller
l'espace disque et définir une rétention avant exploitation réelle.

Arrêter uniquement ce projet avec les mêmes fichiers :

```shell
docker compose -f docker-compose.yml -f compose.monitoring.yml down
```

Le volume Elasticsearch persiste après `down`. Ne le supprimer qu'après avoir
identifié le volume du projet et décidé que ses journaux peuvent être perdus.
Le Compose sans overlay ne dépend pas d'ELK.

## Plan d'industrialisation Orion

Le [dossier technique PDF](docs/documentation-technique-orion.pdf) détaille les
procédures et distingue les contrôles locaux des résultats à confirmer sur GitHub.

### État initial et choix d'outils

Le monorepo contient Spring Boot 3.2.5, Java 17, Gradle Wrapper 8.7 (pas de
Maven), Angular 17.3, TypeScript 5.4 et Karma/Jasmine. Le front possède six
fichiers de tests (composants et services), le back deux tests (démarrage du
contexte et intégration JPA). Le Dockerfile possède trois cibles : front,
back et tout-en-un. Aucun workflow ni fichier Compose n'est fourni à l'origine.

Le build conserve Java 17 et sélectionne Node 20 pour respecter les matrices
[Gradle](https://docs.gradle.org/8.7/userguide/compatibility.html) et
[Angular](https://angular.dev/reference/versions). Node 20 et Angular 17 ne sont
plus maintenus : ce choix transitoire est limité à la démonstration et au build,
sans Node dans l'image finale. Prévoir une migration incrémentale Angular/Node
et Spring Boot avant mise en production, sur une branche dédiée.

### Tests et qualité

| Événement | Contrôles | Décision |
| --- | --- | --- |
| Push et pull request | Builds, JUnit, Karma headless, rapports JaCoCo/LCOV et démarrage Compose sur le runner | Un échec bloque l'intégration. |
| PR de confiance et push sur `main` | SonarQube Cloud, en plus des tests | La Quality Gate bloque la livraison. Aucun secret pour les PR de forks. |
| Une fois par jour | Rejouer la CI de `main`, contrôler les dépendances npm et les images | Examiner les échecs et avis critiques au prochain jour ouvré. |
| Avant chaque mise en service | Démarrer les images à livrer, vérifier le front, une route SPA et les collections de l'API | Pas de mise en service sans smoke test réussi et chemin de retour documenté. |

### Sécurité et sauvegarde

- Utiliser SonarQube Cloud pour relever vulnérabilités, points sensibles à
  examiner, bugs, dette et couverture du nouveau code. La Quality Gate ne
  remplace ni la revue ni le suivi des composants tiers.
- Appliquer [OWASP Top 10](https://owasp.org/Top10/) : revue de l'exposition des
  routes et des accès, contrôle des dépendances, secrets GitHub à portée
  minimale, actions épinglées par SHA, permissions GitHub explicites et absence
  de secrets dans les images ou artefacts. Ne pas exécuter de code d'une PR
  externe dans un contexte qui expose des secrets.
- L'application de démonstration utilise HSQLDB en mémoire : les données
  disparaissent au redémarrage du processus. Ne pas y placer de données
  réelles. Un volume seul ne rend pas cette base persistante.
- Conserver la configuration non sensible dans Git et les images validées
  dans GHCR. Une fois par mois, relancer une version validée dans un
  environnement distinct et vérifier la navigation et l'API. Si une base
  persistante est introduite : sauvegarde chiffrée quotidienne, rétention de
  30 jours et restauration mensuelle testée, avec objectifs initiaux RPO 24 h
  et RTO 4 h, à confirmer avec Orion.

### Publication et déploiement

Construire des images multi-étapes séparées. Exposer uniquement le front sur
l'interface de boucle locale pour la démonstration. Un reverse proxy transmet
les appels d'API au back sur le réseau interne Compose. Publier sur GHCR le
couple d'images validé de `main` sous un tag lié au SHA Git ; redéployer un
couple précédent pour revenir en arrière. Ne pas ouvrir ce CRM sans
authentification sur Internet.

### État de validation

Le build Spring Boot, les deux tests JUnit et la génération JaCoCo ont été
vérifiés sous Java 17. Les neuf tests Angular ont réussi sous Node 20 avec
un navigateur headless et ont généré un rapport LCOV (33,33 % des lignes
couvertes localement, distinct du Quality Gate). Les deux images ont démarré
avec Compose et le smoke test
a passé les contrôles du front, de la route SPA et des collections HAL. Le
transfert des images a été vérifié localement avec `docker save` puis
`docker load`. Un run GitHub a validé les builds, les tests, le démarrage
Compose, la Quality Gate Sonar et la publication du couple sur GHCR.

Le relevé local `npm audit --omit=dev` a signalé huit alertes sur les
dépendances de production (quatre élevées et quatre modérées). Il faut les
qualifier et les corriger avant d'utiliser l'application avec des données
réelles ; un build réussi ne signifie pas que ces risques sont levés.
