# Étude d’exécution distante des dépôts historiques — 11 décembre 2026

**Statut : étude statique seulement, aucun de ces dépôts n’a été exécuté ou envoyé à un service distant.** RemoteRunner demeure non opérationnel. Docker n’est pas installé sur le poste et aucun service distant autorisé n’est connecté. L’analyse ci-dessous lit les fichiers déjà téléchargés ; elle ne lance ni setup.py, ni tests, ni dépendances.

## Inventaire vérifié dans les sources locales

| Projet | Révision retenue | Lanceur observé | Dépendances/contraintes observées |
|---|---|---|---|
| Bottle 0.12.8 | `813be605c1429ed8be53f159fa7c7b3c05dda79e` | `tox.ini` appelle `python test/testall.py`, qui construit une suite unittest | Mako et jinja2 ; le profil py27-most ajoute eventlet/cherrypy/paste/twisted/tornado. L’option `fast` retire explicitement test_server : elle ne doit pas être utilisée silencieusement pour améliorer le score. |
| Click 3.3 | `cdb37dc797ebc1057060586f293ccd50e410a1df` | tox appelle make test ; conftest importe pytest et CliRunner | colorama et pytest. Les tests de terminal dépendent aussi de l’encodage, de la locale et du système. Le runner unittest actuel ne suffit pas pour cette suite. |
| Requests v2.2.1 | `33735480f77891754304e7f13e3cdf83aaaa76aa` | suite historique avec pytest ; requirements.txt conservé | py==1.4.12, pytest==2.3.4, pytest-cov==1.6, invoke==0.2.0 et wheel. Ces versions anciennes ne sont pas garanties compatibles avec Python 3.14. Les besoins réseau doivent être inventoriés avant isolation. |

Preuves : `datasets/sources.json` (commits, licences et empreintes), dossiers non exécutés sous `datasets/benchmarks/`, `tox.ini`, `setup.py`, `requirements.txt` et lanceurs de tests mentionnés. Les exigences trouvées ne constituent pas une résolution de dépendances testée. Aucune compatibilité Python 2/3 n’est affirmée à ce stade.

## Alternative réalisable à étudier

Une VM hébergée éphémère, contrôlée séparément, pourrait construire des images approuvées puis exécuter les suites dans des conteneurs restreints. Docker serait alors nécessaire sur cette VM, pas sur le PC Windows. GitHub Actions est une option de contrôle ; une VM dédiée sans identités persistantes en est une autre. Un runner personnel persistant partagé avec des secrets n’est pas approprié pour du code inconnu.

Les dépendances et images doivent être épinglées et préparées par le contrôle de confiance avant l’exécution du projet. Le processus de test reçoit uniquement une copie de sources autorisées et le lanceur adapté, sans `.env`, clé Groq, base métier, credentials Git ou socket Docker. Réseau externe coupé, utilisateur non privilégié, volumes restreints, limites CPU/RAM/processus, délai imposé côté contrôle et résultats bornés. Un besoin HTTP interne peut demander des services de test dans une enceinte réseau fermée ; l’accès Internet général ne doit pas être utilisé pour rendre arbitrairement les tests passants.

Le masque des logs et les runners GitHub hébergés ne constituent pas à eux seuls une frontière suffisante : la documentation décrit les risques d’[exfiltration et de vol du jeton du job](https://docs.github.com/en/actions/concepts/security/compromised-runners). La [référence de sécurité Actions](https://docs.github.com/en/actions/reference/security/secure-use) préconise permissions minimales, actions maîtrisées et prévention des injections. Ces sources motivent le modèle de menace ; elles n’attestent pas que notre proposition a été testée.

## Protocole à valider après autorisation

1. Revue de l’archive publique exacte, licence, dépendances et lanceur ; manifeste des données transmissibles. Aucun fichier privé ou secret.
2. Validation de l’infrastructure éphémère avec des tests négatifs de réseau, accès disque, processus, sortie excessive et délai.
3. Baseline Python 2 dans l’environnement historique, collection complète des identifiants, succès/échecs/ignorés et services nécessaires.
4. Migration sur copie et exécution Python cible avec le même inventaire. Un échec de dépendance ou de collecte reste un blocage technique, pas une régression établie.
5. Vérification des empreintes de requête/réponse, conservation des journaux et nettoyage de la VM. Aucun résultat HTTP ou succès de build ne remplace les tests fonctionnels.

Le workflow exemple de docs reste volontairement bloquant et hors `.github/workflows`. Aucune activation, publication, création de dépôt ou transmission de code n’a eu lieu. Le manque de validation distante est une limite ouverte du projet, pas une raison d’assouplir les autorisations locales.


## Vérification de l’import GitHub lors de l’audit final

L’API a réellement importé Bottle au commit 813be605c1429ed8be53f159fa7c7b3c05dda79e. L’analyse statique a inventorié 34 fichiers Python, 7 525 lignes et 25 fichiers de tests reconnus par le détecteur courant. La migration est BLOCKED avant baseline, sans exécuter le dépôt et sans appel Groq pour ce preflight. Preuve : reports/github-import-validation.json. Cela valide l’import et le refus local, pas une migration ni une exécution distante.
