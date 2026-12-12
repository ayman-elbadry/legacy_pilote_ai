# Livraison auditée du 11 décembre 2026

Voir [FINAL_ACCEPTANCE_REPORT.md](../FINAL_ACCEPTANCE_REPORT.md), [FINAL_AUDIT.md](../FINAL_AUDIT.md), [installation](../docs/INSTALLATION_FINALE.md) et le dossier FINAL_DELIVERY.

Campagne historique : 44 observations sur 75, 31 absentes pour quota. La reprise utilise scripts/resume_frozen_campaign.py ; les corrections du produit restent séparées. Migration Groq réelle du produit audité : semantics, fbed1196-31e8-4681-8032-d64f7940731c, 6 328 tokens déclarés, baseline 3 tests, 2 régressions puis 3 tests réussis.

Démarrer depuis le dossier extrait avec Install-LegacyPilot.ps1, configurer son .env privé, puis Start-LegacyPilot.ps1. La précédente livraison est conservée dans archive et dans le checkpoint Git 302ff08.
