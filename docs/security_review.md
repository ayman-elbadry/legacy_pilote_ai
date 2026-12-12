# Revue des contrôles d’exécution — 10 décembre 2026

La revue porte sur l’exécution locale de fixtures de confiance ; elle ne certifie pas une sandbox Windows. Voir [les limites détaillées](no_docker.md). Les tests vérifient le refus des imports externes, changements de source/tests, fichiers supplémentaires, manifeste altéré, faux workspace et modification de la copie avant exécution. Les tests d’intégration exécutent vraiment Python 2 et 3 sur les fixtures approuvées.

Le dernier rapport Bandit contient 20 signalements : 19 faibles, 1 moyen, 0 élevé. Ce décompte ne prouve pas l’absence de vulnérabilités ; les résultats bruts sont dans `reports/bandit.json`.

| Règle | Revue |
|---|---|
| B404 / B603 | Les sous-processus sont réels. Les appels locaux ont arguments contrôlés, shell=False, timeout et interpréteur absolu. Ils sont restreints par provenance et contenu audité. Ils ne constituent pas une isolation OS. |
| B607 | Git/Docker et outils de contrôle utilisent des exécutables du PATH du développeur. Le poste et son PATH font partie de la base de confiance ; le code du projet ne choisit pas une commande shell. |
| B406 | L’API importe `xml.sax.saxutils.escape` pour échapper le texte des PDF, pas pour parser un XML fourni par le projet. |
| B105 | `token_usage: 0` initialise un compteur de consommation ; ce n’est pas un mot de passe codé en dur. |
| B108 | `/tmp:rw,noexec,nosuid,size=32m` configure un tmpfs dans le conteneur Docker, pas un fichier temporaire prévisible sur l’hôte. Cette topologie demeure non testée sur ce PC. |

La clé Groq reste dans `.env` ignoré par Git et n’est pas fournie au processus des tests. Les rapports exposent des versions, chemins et preuves, pas la configuration secrète. Le runner distant ne transmet rien ; sa validation et toute publication nécessitent un travail et une autorisation distincts.


L’audit final détaillé est FINAL_AUDIT.md. Le nouveau parcours de revue humaine des ZIP, son registre signé et les limites de confiance sont décrits dans DEVELOPER_REVIEW.md. Chaque variante inconnue attend une revue distincte et le code nécessitant isolation reste bloqué. Les empreintes ne remplacent pas l’examen du code, et une clé HMAC ne protège pas contre un compte Windows compromis. Les credentials connus sont refusés à l’import, à la lecture d’agent et à l’export ; leur détection n’est pas universelle.
