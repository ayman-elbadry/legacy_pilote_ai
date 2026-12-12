# LegacyPilot AI

Application académique de migration **Python 2.7 vers Python 3**, avec quatre agents, LangGraph, Tree-sitter, Fissix et Groq. Backend FastAPI, interface React/TypeScript et persistance SQLite.

![LegacyPilot AI](deliverables/screenshots/dashboard.png)

## Démarrer sur Windows

Prérequis : **Python 3.14**, Node.js avec npm et Git. La baseline locale nécessite également **Python 2.7.18**, à installer séparément si absent. Docker est optionnel.

Depuis le dossier cloné :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Install-LegacyPilot.ps1
# Configurer sa propre clé GROQ_API_KEY, un LLM_MODEL accessible,
# PYTHON2_PATH et PYTHON3_PATH dans le .env privé créé par l'installation.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1
```

Interface : **http://127.0.0.1:5173** · API : **http://127.0.0.1:8000/docs**.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-LegacyPilot.ps1 -Stop
```

L'installation utilise un environnement Python propre au projet et les fichiers de dépendances verrouillées. Elle ne modifie pas le Python système et n'installe pas Python 2 silencieusement. Elle a été vérifiée dans un nouveau dossier sur le poste de développement, sans recopier le venv, node_modules ou le .env privé ; un second PC physique n'a pas été testé.

## Démonstration et sécurité

Dans **Nouvelle migration**, choisir **Fixture approuvée → semantics**, examiner le plan puis l'approuver. Une migration réelle avec les quatre agents et Groq a produit : **3 tests de baseline, 2 régressions de division, feedback, correction et 3 tests finaux réussis**. Les preuves sont dans [le dossier de l'exécution auditée](deliverables/defense/semantics_product_audited/README.md).

Un ZIP ou dépôt GitHub inconnu est inventorié sans être exécuté. Une autorisation du plan ne donne aucune autorisation d'exécution. Le [parcours de revue développeur](docs/DEVELOPER_REVIEW.md) lie l'autorisation à des empreintes précises ; chaque variante inconnue exige une nouvelle revue. Les agents ne peuvent pas s'accorder cette autorisation. **subprocess et venv ne sont pas des sandboxes**. Les cas nécessitant une isolation restent bloqués.

Le runner distant, une migration fonctionnelle de dépôts externes, Docker et PostgreSQL ne sont pas validés dans cette livraison. Aucun langage autre que Python 2.7 vers Python 3 n'est annoncé comme implémenté.

## Validation et résultats

Dernière validation locale conservée : **151 tests backend, 11 tests frontend et 7 parcours Chromium réussis**, build et Ruff réussis. Les doublures des tests du produit sont distinguées des véritables exécutions Groq. Voir [le rapport d'acceptation](FINAL_ACCEPTANCE_REPORT.md) et [l'audit](FINAL_AUDIT.md).

Les [25 observations initiales](experiments/local_matrix.json) et la [campagne répétée](experiments/reliability-v2/summary.json) restent séparées. La campagne contient **44 observations sur 75 prévues** ; **31 essais ne sont pas exécutés**, après épuisement du quota quotidien Groq. Les blocages, effectifs et dénominateurs sont conservés. Ces mesures ne démontrent pas de supériorité générale du multi-agents.

Après arrêt des services, reprendre uniquement les essais absents avec le moteur historique vérifié :

```powershell
.\.venv\Scripts\python.exe scripts/resume_frozen_campaign.py --approve-reviewed-plans
.\.venv\Scripts\python.exe scripts/summarize_reliability.py
```

Les corrections du produit ne sont pas mélangées aux conditions de cette campagne. Les sources figées et leurs empreintes restent fournies dans les archives expérimentales.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
Set-Location frontend
npm.cmd test
npm.cmd run build
```

Les parcours navigateur nécessitent les services démarrés et Chromium installé par Playwright. Leur scénario sur une exécution historique peut être ignoré dans une installation neuve sans base de migrations : aucune migration fictive ne le remplace.

## Documentation et soutenance

- [Installation détaillée](docs/INSTALLATION_FINALE.md) et [guide utilisateur](docs/user_guide.md).
- [Architecture](docs/architecture.md), [graphe LangGraph](deliverables/figures/langgraph_reel.mmd) et [scénario de démonstration](docs/demo.md).
- [Rapport académique final](deliverables/rapport_academique_final.pdf) et [rapport pédagogique](deliverables/rapport_pedagogique.pdf).
- [Guide du code](deliverables/guide_code_fichier_par_fichier.pdf) et [points à maîtriser](deliverables/points_a_maitriser.pdf).
- [Présentation PowerPoint](deliverables/presentation_soutenance_finale.pptx), [version PDF](deliverables/presentation_soutenance_finale.pdf) et [notes orales](deliverables/SCRIPT_SOUTENANCE.md).

Les captures réelles et preuves textuelles utiles sont incluses. Les vidéos locales, archives de livraison dupliquées, anciennes éditions des rapports, dépendances installées et données privées ne sont pas publiées. Les préfixes de chemins personnels dans les copies scientifiques sont expurgés ; les verdicts et compteurs restent ceux des exécutions réelles. Voir [la note de publication](PUBLICATION.md).

## Licence

[Licence du projet](LICENSE). Les références et preuves de licence des corpus publics sont dans `datasets/sources.json` et `datasets/license-evidence/` ; leurs dépôts complets ne sont pas vendoriés.
