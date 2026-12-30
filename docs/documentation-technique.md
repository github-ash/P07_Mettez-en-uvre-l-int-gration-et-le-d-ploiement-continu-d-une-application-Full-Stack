# Documentation technique — MicroCRM Orion

Industrialisation de l’intégration et du déploiement continus

Option B — scénario Orion

Édition du 30 décembre 2026

## Objet du dossier

Ce dossier décrit la chaîne de livraison du CRM de démonstration Orion, de la modification du code jusqu’à la publication d’un couple d’images. Il distingue les contrôles vérifiés localement des opérations qui nécessitent les comptes GitHub et SonarQube Cloud de l’organisation.

## Parcours de lecture

- 02 — Introduction et audit du socle
- 03 — Structure du pipeline
- 04 — Reproductibilité et configuration
- 05 — Images et orchestration
- 06 — Livraison et retour arrière
- 07 — Plan de testing périodique
- 08 — Plan de sécurité
- 09 — Monitoring et indicateurs
- 10 — Sauvegarde, restauration et mises à jour

---

# 1. Introduction et audit du socle

## Contexte et objectif

Le CRM illustre la gestion d’individus et d’organisations. Avant industrialisation, le lancement reposait sur des commandes manuelles. L’objectif est de reproduire les builds, de rendre les tests et la qualité visibles et d’empêcher une publication à partir d’un commit non validé.

## Inventaire initial

- Back-end : Spring Boot 3.2.5, Java 17, Spring Data REST et JPA, HSQLDB en mémoire. Le Gradle Wrapper 8.7 fait foi : aucun POM Maven n’est fourni.
- Front-end : Angular 17.3 et TypeScript 5.4. Le fichier de verrouillage est exploité via npm ci. Karma et Jasmine exécutent les tests en navigateur.
- Tests fournis : démarrage du contexte Spring, recherche JPA par e-mail et six fichiers de tests Angular couvrant principalement la création des composants et services.
- Déploiement historique : Dockerfile multi-cibles, sans Compose ni workflow GitHub Actions dans le socle local. L’ancienne URL d’API dépendait de localhost dans le navigateur.

## Veille et arbitrages

Le back a été mis à niveau vers Spring Boot 4.2.1 et Gradle Wrapper 8.14.4, avec Java 17. Angular 17.3 est compatible avec Node 20, pas avec Node 24 dans sa matrice publiée. Node 20 est un choix de compatibilité temporaire, réservé au build ; la migration d’Angular reste nécessaire avant exploitation réelle.

Références : angular.dev/reference/versions ; docs.gradle.org/8.14.4/userguide/compatibility.html ; docs.spring.io/spring-boot/system-requirements.html.

---

# 2.1 Structure du pipeline CI/CD

## Exécution et dépendances

Push, pull request vers main, planification et lancement manuel déclenchent le workflow. Deux jobs démarrent en parallèle : le job de build/tests/qualité et le job de construction et de démarrage Compose. Sur un push de main, le job de publication s’exécute après succès des deux autres ; un dernier job récupère le couple publié et vérifie son démarrage.

Le lancement manuel peut activer les contrôles périodiques grâce à l’option run_periodic_checks. Cette option ne publie pas d’images. La planification quotidienne reste indépendante et son exécution doit être vérifiée dans Actions après son prochain déclenchement.

## Builds, tests et qualité

Les étapes Java valident le Wrapper, compilent le projet, créent le JAR, exécutent JUnit et exportent JaCoCo. Les étapes Angular installent strictement les dépendances verrouillées, construisent le front et exécutent Karma en mode headless avec sortie LCOV. Les rapports sont accessibles dans l’artefact rapports-tests-et-audit pendant 14 jours.

L’analyse Sonar exploite les classes compilées et les couvertures sans reconstruire le code. L’attente du Quality Gate fait partie du job : une erreur d’analyse ou un résultat refusé empêche la publication. Le scan authentifié n’est pas exécuté sur les PR externes ou Dependabot.

## Pourquoi ces actions ?

Les actions maintenues du catalogue GitHub configurent les environnements, les caches et le transfert des artefacts. Les actions Gradle et SonarSource gèrent la validation du Wrapper et l’analyse. Les références par SHA limitent le risque de déplacement d’un tag. La logique métier reste lisible dans le YAML et ne dépend pas d’un runner interne.

---

# 2.2 Scripts et 2.3 Reproductibilité

## Commandes de développement

- Back : depuis back, lancer sh ./gradlew build jacocoTestReport ou gradlew.bat sous Windows avec Java 17. Puis démarrer le JAR du répertoire build/libs.
- Front : depuis front, exécuter npm ci puis npm start. Le serveur Angular relaie /api vers localhost:8080. Le front de développement écoute sur localhost:4200.
- Tests Angular : npm test -- --watch=false --browsers=ChromeHeadless --code-coverage. Si nécessaire, renseigner CHROME_BIN avec le chemin du navigateur.
- Vérification réseau : scripts/smoke-compose.sh prend une URL de base optionnelle. Il attend l’API, vérifie la forme HAL des deux collections et vérifie que la page d’accueil et une route profonde renvoient le shell Angular.

## Configuration initiale GitHub

Importer le dépôt approuvé dans SonarQube Cloud ; sélectionner l’analyse par GitHub Actions et désactiver l’analyse automatique. Activer l’analyse sans secret pour GitHub Actions dans l’organisation Sonar. Dans GitHub, renseigner les variables SONAR_ORGANIZATION et SONAR_PROJECT_KEY. Le job obtient par OIDC un jeton temporaire limité au projet, transmis uniquement au scanner ; aucun jeton permanent n’est stocké. Ce réglage concerne les projets liés de l’organisation : limiter l’écriture sur leurs dépôts, car leurs workflows peuvent demander un jeton d’analyse.

Configurer ensuite la protection de main avec une revue et les deux jobs requis. Pour reproduire un échec, ouvrir le run, lire l’étape en erreur, récupérer les rapports, reproduire localement et relancer le job via Actions. Tenir compte de la politique des secrets pour les contributeurs externes.

---

# 3.1 Images et 3.2 Orchestration

## Construction et exécution

Le Dockerfile construit Angular dans un stage Node 20 et ne copie dans l’image Caddy que les fichiers statiques. Le back est compilé avec le JDK Temurin 17 ; le JAR exécutable est copié dans un JRE Temurin 17. Les caches, builds locaux et dépendances npm du poste sont exclus du contexte de copie. Aucun besoin de Node ni de Gradle dans les images d’exécution.

Les processus tournent avec un UID non privilégié. Compose supprime les capacités Linux et interdit l’obtention de privilèges supplémentaires. Caddy écoute au port 8080 dans son conteneur et publie le port hôte uniquement sur 127.0.0.1. Spring écoute sur le réseau interne sans port publié. La base en mémoire est embarquée dans la JVM : il n’y a ni service de base distinct ni volume de données à protéger aujourd’hui.

## Flux d’une requête

Navigateur → Caddy → fichiers Angular pour l’interface ; Caddy → Spring pour /api. Une route Angular ouverte directement retourne index.html ; les routes d’API n’empruntent pas ce fallback. L’origine unique évite le CORS permissif du socle. Le back prend en compte les en-têtes transmis par le proxy pour produire des liens HAL publics.

## Lancement

Depuis la racine : docker compose config --quiet, puis docker compose up --build --detach. Vérifier avec docker compose ps et ouvrir http://127.0.0.1:8080. Arrêter avec docker compose down. Ne pas exposer cette démonstration sans authentification à un réseau public.

---

# 3.3 Publication et déploiement

## Contrat de publication

Le job Compose exporte les deux images après le smoke test. Sur un push de main, il remet l’archive temporaire au job de publication. Celui-ci charge les mêmes images ; il ne relance pas le build. Sa permission packages:write est isolée des jobs qui exécutent du code de PR. Les deux références GHCR comportent le SHA Git et sont affichées dans le résumé du run. Un job distinct, limité à packages:read, télécharge ensuite les deux images et rejoue le smoke test avec Compose.

Une publication en deux opérations n’est pas atomique : une image peut être présente si le deuxième push échoue. Utiliser uniquement le couple issu d’un run terminé avec succès. Une référence vers un digest peut être conservée par l’exploitant pour figer une restauration longue durée. Les références SHA identifient le code mais ne remplacent pas un digest de registre.

## Déploiement contrôlé

- Choisir un run vert et copier ses deux références dans FRONT_IMAGE et BACK_IMAGE.
- Pour des paquets privés, authentifier Docker avec un accès de lecture.
- Exécuter docker compose pull, puis docker compose up --detach --no-build.
- Exécuter le smoke test et examiner les journaux. Noter le SHA et le résultat dans le registre d’exploitation.

## Retour arrière

Réutiliser les deux références du dernier run sain et répéter pull, démarrage et smoke test. Vérifier à nouveau le front, les collections et les liens publics. Le workflow publie les images ; il ne déploie pas de serveur cible. Aucune release GitHub SemVer n’est déclenchée par cette version du pipeline.

---

# 4. Plan de testing périodique

## Couverture des contrôles

- Angular : tests de services et de composants en navigateur headless, test du contrat HTTP de l’association d’un individu à une organisation et rapport LCOV.
- Java : démarrage du contexte Spring, intégration JPA et rapport JaCoCo. Le dépôt ne contient pas une suite complète de tests métier.
- Compose : disponibilité du front, fallback d’une route profonde, réponse HAL de /api/persons et /api/organizations. Ce contrôle n’exécute pas tout le parcours utilisateur dans un navigateur.
- Reprise : export des données fictives, refus d’une cible non vide, restauration dans une instance Compose jetable et comparaison des attributs et associations.
- SonarQube Cloud : défauts de qualité et de sécurité sur le code analysé, couverture et Quality Gate. Les dépendances et couches d’images font l’objet de contrôles séparés.

## Cadence et réponse aux échecs

- Push : valider chaque modification. Les rapports servent au diagnostic sans publier les branches de travail.
- Pull request : empêcher les régressions avant la fusion ; vérifier la qualité lorsque le contexte d’analyse est autorisé.
- Quotidien à 03 h 25 UTC : rejouer main, auditer les dépendances npm de production et scanner les deux images. Examiner les alertes élevées au prochain jour ouvré.
- À la demande : lancer les mêmes contrôles périodiques via run_periodic_checks pour vérifier immédiatement leur fonctionnement, sans attendre le cron.
- Avant déploiement : redémarrer le couple publié et vérifier les routes. En préproduction, ajouter un essai manuel de création, édition et association avec des données d’essai.

Une compilation, un test, un smoke test ou un Quality Gate en échec bloque la livraison. Les alertes périodiques de dépendances déclenchent un traitement, pas une correction automatique.

## Résultats et limites observés

Le run GitHub 52720324843 a réussi les contrôles de build, de tests, la Quality Gate, la publication et le smoke test du couple d’images publié. Ses rapports indiquent deux tests JUnit sans échec et neuf tests Angular. JaCoCo couvre 37 lignes sur 65 (56,92 %) et 2 branches sur 8 (25 %). Le LCOV Angular couvre 39 lignes sur 117 (33,33 %) et 2 branches sur 21 (9,52 %). Ces chiffres décrivent le code instrumenté dans chaque rapport, pas l’ensemble des comportements métier.

Priorité aux tests de validation, d’erreur et de modification des personnes et organisations, puis à un parcours de bout en bout avec données fictives. Suivre l’évolution des lignes et branches couvertes à chaque PR ; une couverture supérieure ne prouve pas l’absence de défaut. Conserver les rapports du run pour expliquer les écarts entre outils.

---

# 5. Plan de sécurité

## Analyse et limites des résultats

SonarQube Cloud relève des vulnérabilités, des points sensibles à examiner, des défauts de maintenabilité et de fiabilité. Avant acceptation, consigner le lien de l’analyse, la décision du Quality Gate, la couverture du nouveau code, les alertes non traitées et leur propriétaire. Les résultats d’une analyse automatique ne remplacent pas la validation du workflow CI et de ses rapports de couverture.

Relevé de l’analyse publique du 30 décembre 2026 : Quality Gate accepté sur le nouveau code ; couverture globale Sonar 37,6 %, couverture des lignes 41,3 %, 24 bugs, 9 code smells, aucune vulnérabilité ni hotspot signalé. Sonar compte 33 problèmes ouverts : 30 majeurs, 2 mineurs et 1 critique. Ces métriques sont datées et leurs périmètres diffèrent des rapports JaCoCo et LCOV ; le zéro ne garantit pas l’absence de vulnérabilité.

Le problème critique est la règle TypeScript S7059 dans person-details.component.ts : opération asynchrone lancée dans le constructeur. La déplacer dans un cycle de vie adapté et traiter les erreurs, puis réanalyser. Les alertes S9383, nombreuses, concernent la gestion des promesses ; examiner également les champs de formulaire sans libellé et les règles d’accessibilité. Trier les anomalies par impact et affecter un responsable : la gravité historique d’un problème n’est pas à confondre avec une vulnérabilité de sécurité.

L’installation npm en build local a signalé 102 avis toutes dépendances confondues, dont 57 élevés et 7 critiques, lors de ce relevé. Ce nombre n’est ni un résultat Sonar ni une mesure de l’exploitabilité dans le conteneur final. Le tri doit distinguer dépendances de build, packages effectivement embarqués et contexte d’exposition.

Le contrôle périodique lancé manuellement le 30 décembre 2026, run GitHub 52730252178, a effectivement exécuté npm audit et les deux scans Trivy. Pour les dépendances npm de production, le rapport JSON indique 4 avis élevés et 4 modérés, sans critique. Trivy signale notamment 12 alertes critiques et 34 élevées dans les bibliothèques Java de l’image back, ainsi que d’autres alertes élevées dans les couches et l’image front. Ces nombres sont datés, propres à chaque outil et ne démontrent pas à eux seuls l’exploitabilité ; vérifier les dépendances concernées, leur usage et les correctifs disponibles.

Après mise à niveau du back vers Spring Boot 4.2.1, Trivy 0.70.0 n’a trouvé localement aucune alerte élevée ou critique dans les 77 bibliothèques Java détectées. Il signale encore 6 alertes élevées dans la couche Ubuntu et 5 dans un binaire Go inclus dans l’image ; l’image front reste à traiter. Les deux tests Java et un exercice complet de restauration par l’API ont réussi sur cette version.

Ces contrôles périodiques produisent des rapports mais ne bloquent pas le workflow ; son succès ne signifie donc pas absence de vulnérabilités. Priorité : qualifier et corriger les alertes restantes, migrer Angular vers une version maintenue, mettre à jour les images, puis reconstruire, retester et rescanner avant toute exploitation réelle. La planification quotidienne est configurée mais son déclenchement automatique reste à observer ; le run cité a été lancé manuellement.

## Risques et mesures OWASP

- Contrôle d’accès : ni identité ni autorisation métier dans cette démonstration. Maintenir l’accès sur boucle locale ; prévoir SSO, rôles, journalisation et TLS avant tout accès réel.
- Chaîne d’approvisionnement : actions épinglées, Wrapper vérifié, npm ci, scans d’images et traitement planifié des dépendances obsolètes.
- Mauvaise configuration et secrets : accès minimal, aucun secret sur une PR externe, rotation ciblée et suppression des valeurs exposées.
- Remédiation : qualifier les alertes critiques immédiatement, planifier une correction séparée, rejouer les contrôles puis conserver la preuve de résolution.

Références : owasp.org/Top10/ ; rules.sonarsource.com ; docs.sonarsource.com/sonarqube-cloud/.

---

# 6. Monitoring, métriques et KPI

## Mesures DORA à suivre

- Lead time : temps entre enregistrement du changement et mise en service réussie ; relever la médiane mensuelle.
- Fréquence de déploiement : nombre de mises en service réussies par semaine, et non le nombre de pushs Docker.
- Temps de rétablissement : intervalle entre le début d’un incident de changement et le rétablissement ; relever la médiane des incidents.
- Taux d’échec des changements : déploiements qui nécessitent correction ou retour arrière, divisés par le total des déploiements sur la période.

Aucun historique de production n’est disponible. Ces quatre mesures restent non observées, plutôt que déclarées à zéro. Un registre d’exploitation doit relier pour chaque mise en service le changement, le SHA, l’heure, l’incident éventuel et l’heure du rétablissement.

## Analyse de maturité et collecte proposée

La maturité est initiale : la validation et la publication des images sont automatisées, mais aucun déploiement de production, incident ou rétablissement n’est tracé. Le temps d’un workflow GitHub mesure la CI, pas le lead time DORA ; le nombre de pushs GHCR ne mesure pas la fréquence de déploiement. Aucun classement DORA chiffré ne peut être justifié à ce stade.

Après chaque mise en service réelle, l’équipe d’exploitation enregistre environnement, service, identifiant du changement, SHA et heures de commit et de déploiement réussi. Elle rattache les incidents et retours arrière à la mise en service, avec début et fin d’incident. En revue mensuelle : compter les mises en service réussies par semaine, calculer la médiane commit-vers-production, le nombre de déploiements ayant causé un incident divisé par le nombre de déploiements évalués, puis la médiane début-vers-rétablissement. Consigner la fenêtre d’observation et les changements encore trop récents pour évaluer l’échec ; distinguer zéro événement de données absentes.

## Calcul pédagogique sur un exercice isolé

Le 30 décembre 2026, sur le seul environnement local orion-soutenance, le commit de documentation a651390 a été suivi d’une recréation réussie du back à 10 h 14 min 36,706 s UTC. Ce commit ne modifiait pas le code métier : il sert uniquement de repère temporel pédagogique. Un second déploiement volontairement invalide a produit une réponse 502 ; un retour à la configuration précédente a rétabli une réponse 200 à 10 h 14 min 42,510 s. La chronologie chiffrée figure dans docs/exercice-observabilite.json.

Sur cet échantillon de démonstration : un déploiement avant réussi et un déploiement avant défaillant, hors retour arrière, soit un taux d’échec de 1/2 = 50 % ; une mise en service réussie pendant l’exercice ; un délai commit-vers-mise en service de 37 min 42,706 s ; un rétablissement de 5,019 s après détection du 502, ou 5,804 s après le début du déploiement invalide. Ce sont des calculs pédagogiques sur une seule séquence, pas des métriques DORA de production ni un classement de maturité. Une période plus longue et des événements réels restent nécessaires.

## Tableau de bord et alertes

Dans GitHub Actions, suivre la durée de build et de tests, la part des runs réussis et les échecs de publication. Dans SonarQube Cloud, suivre le Quality Gate, la couverture du nouveau code et l’âge des alertes ouvertes. En exploitation, ajouter un contrôle de disponibilité HTTP et un taux de réponses 5xx (5xx / requêtes) par fenêtre de cinq minutes.

Traiter une publication échouée ou une indisponibilité en priorité. Identifier ensuite les tests instables et les durées anormales via une revue hebdomadaire. Objectifs et alertes chiffrés à calibrer après les premières semaines, avec des volumes suffisants pour éviter les seuils trompeurs.

## Collecte locale ELK et KPI applicatifs

L’overlay Compose optionnel transmet les sorties front et back via le pilote Docker GELF à Logstash, qui alimente Elasticsearch ; Kibana permet de filtrer et visualiser les index orion-logs-*. Le fichier Compose principal reste utilisable seul. La procédure de démarrage, création de la vue de données et visualisations Lens figure dans le README.

Le journal d’accès Caddy fournit le statut et la durée en secondes, sans URL, IP cliente ni en-têtes. Sur les événements HTTP uniquement, suivre le nombre de requêtes par minute et ses pics, le taux de réponses 5xx sur le nombre total de réponses, et le 95e percentile de durée. Examiner en parallèle les erreurs applicatives Spring. Ces indicateurs d’accès au proxy ne remplacent ni les mesures internes, ni les traces distribuées.

Toutes les versions Elastic sont alignées. En test local isolé, Kibana était accessible, les journaux des deux services ont été indexés, et des requêtes 200 et 502 ont produit statut et durée numériques sans les marqueurs fictifs de l’URL ou des en-têtes. La commande scripts/setup-monitoring.py installe la vue de données et le tableau de bord versionné : volumétrie, nombre de 5xx, taux de 5xx et latence p95. Les quatre graphiques ont été affichés dans Kibana. L’application a répondu pendant un arrêt de Logstash. Le démarrage de l’overlay attend le pipeline, mais GELF/UDP peut perdre des messages lors d’une panne et biaiser volumes et taux.

Durant l’exercice local entre 10 h 14 min 29,349 s et 10 h 14 min 47 s UTC, Elasticsearch a compté 29 accès : 7 réponses 200 et 22 réponses 502, soit 75,86 % de 5xx et un p95 de 0,138 s. Les 29 accès appartiennent à une minute partielle ; ils incluent les vérifications répétées au démarrage et la panne volontaire, et ne décrivent pas une charge réelle. Le pic d’erreurs signale l’indisponibilité provoquée du back ; la priorité est d’améliorer la disponibilité au déploiement et d’ajouter des alertes externes. Aucun seuil de production ne peut être calibré sur cet échantillon.

La démonstration désactive la sécurité Elasticsearch et la télémétrie Kibana vers Elastic ; Kibana et le port GELF sont limités à la boucle locale, sans authentification ni TLS. Ne pas utiliser de données réelles : les logs Spring restent susceptibles d’en contenir. Un contrôle synthétique externe doit vérifier périodiquement que des événements récents arrivent. Aucune alerte automatique ni politique d’expiration des index n’est incluse : surveiller l’espace et définir rétention et suppression avant exploitation. Pour un usage réel, activer TLS et authentification, filtrer les données, contrôler les accès, utiliser une collecte acquittée et tester sauvegarde et restauration.

---

# 7. Sauvegarde et 8. Plan de mise à jour

## Sauvegarde et restauration

Aujourd’hui HSQLDB réside en mémoire : un arrêt perd les enregistrements modifiés, et le redémarrage recharge seulement les données de démonstration. Ne pas confondre restauration de l’image et restauration des données.

Conserver Git comme référence de configuration et GHCR pour les couples validés nécessaires au retour arrière. Chaque mois, démarrer une ancienne version validée dans un environnement séparé, exécuter le smoke test et consigner la durée et les écarts. Réinjecter séparément les secrets depuis le coffre approuvé, sans les sauvegarder avec le code.

La démonstration dispose d’un export/import logique automatisé par API locale : scripts/demo_backup.py enregistre les attributs des personnes et organisations et leurs associations ; il refuse une cible non vide. scripts/test-demo-backup.sh crée une cible jetable, vérifie et retire uniquement ses données d’exemple, restaure, puis compare les attributs et les liens ; la CI exécute cet exercice à chaque changement. Une restauration locale de deux personnes liées à une organisation a été vérifiée. Le JSON n’est pas chiffré, l’export n’est pas atomique et nécessite l’arrêt des écritures ; identifiants et dates sont régénérés. N’utiliser que des données fictives. En cas d’échec, la cible peut être partielle et doit être recréée si elle est jetable. Les commandes et limites figurent dans le README.

En cas d’ajout de persistance : export natif quotidien chiffré, rétention initiale de 30 jours et copie hors hôte avec accès restreint. Restaurer chaque mois dans une base isolée ; vérifier intégrité, comptages et parcours métier. Viser initialement RPO 24 heures et RTO 4 heures, à confirmer après un exercice réel. Suspendre les écritures et impliquer le responsable des données avant restauration en production.

## Maintien des outils

Chaque mois, revoir les versions Java, Gradle, Node, Angular et Spring, les bases Docker et les actions GitHub. Corriger les alertes prioritaires sans attendre la revue mensuelle. Mettre à niveau via PR ciblée avec lockfile régénéré, couverture et smoke test. Migrer Angular progressivement vers une version maintenue et sélectionner un Node encore supporté ; valider ensuite une version Spring Boot maintenue. Ajuster le plan en fonction du risque et des résultats, sans appliquer de mise à jour forcée non testée.

Pour Elasticsearch, Logstash et Kibana, vérifier mensuellement les correctifs et les compatibilités Elastic ; conserver des versions alignées et suivre la procédure officielle de migration avant changement majeur. Tester les trois images, l’ingestion, les visualisations et la restauration dans un environnement isolé avant mise en service. Les index locaux de démonstration ne sont pas sauvegardés automatiquement ; décider explicitement de leur durée de conservation et de leur intérêt avant suppression.
