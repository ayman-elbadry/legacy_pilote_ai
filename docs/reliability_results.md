# Résultats et dénominateurs

| Configuration | N observé | Succès | Global | Blocage | Parmi essais exécutés |
|---|---:|---:|---:|---:|---:|
| A | 7 | 6 | 85.7 % | 0.0 % | 6/7 = 85.7 % |
| B | 8 | 4 | 50.0 % | 12.5 % | 4/7 = 57.1 % |
| C | 5 | 5 | 100.0 % | 0.0 % | 5/5 = 100.0 % |
| D | 9 | 4 | 44.4 % | 55.6 % | 4/8 = 50.0 % |
| E | 15 | 6 | 40.0 % | 0.0 % | 6/15 = 40.0 % |


{
  "global": "successes / all observed trials; unexecuted plans excluded and reported separately",
  "blocked": "security + technical + provider blocks / all observed trials",
  "conditional_execution": "successes / trials with passing real baseline and at least one real target test process; includes partial trials later blocked",
  "conditional_evaluable": "successes / terminal success or functional failure only; excludes unresolved blocks and can be misleading at very small n"
}

Trois répétitions LLM non obtenues à cause du quota TPD. Voir le manifeste et les données brutes ; les observations non lancées restent séparées.
