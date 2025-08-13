# ProjetLavage

Surveillance d'une machine à laver via une prise intelligente Emporia (smart plug) en utilisant l'API cloud non-officielle (PyEmVue).

## Objectif

Détecter automatiquement la fin d'un cycle de lavage en surveillant la puissance instantanée (W). Quand la consommation reste sous un seuil (ex: < 5W) pendant une durée définie, envoyer une notification.

## Structure du projet

```
requirements.txt
.env.example
config.yaml
washing_monitor.py
emporia_client.py
list_devices.py
README.md
```

## Installation

Prérequis: Python 3.10+

1. Créer et activer un virtualenv (recommandé)
2. Installer les dépendances

```
pip install -r requirements.txt
```

## Configuration

1. Copier `.env.example` vers `.env` et remplir vos identifiants Emporia:

```
EMPORIA_USERNAME="votre_email"
EMPORIA_PASSWORD="votre_mot_de_passe"
```

2. Éditer `config.yaml`:

```
device_gid: 123456789        # GID de la smart plug (voir script list_devices.py)
device_channel: 1            # Canal (souvent 1 pour une prise)
poll_interval_seconds: 15    # Fréquence de lecture
idle_watt_threshold: 5       # Seuil sous lequel on considère la machine comme arrêtée
idle_stable_duration_seconds: 180  # Durée continue sous le seuil pour déclarer FIN
minimum_runtime_seconds: 120 # Ignore une fin avant que cette durée totale ne soit atteinte
notification:
	mode: print                # print | toast | webhook
	webhook_url: ""            # Optionnel si mode=webhook
	toast_app_id: "ProjetLavage" # Pour Windows toast
logging:
	level: INFO                # DEBUG, INFO, WARNING, ERROR
simulate: false              # true pour simuler une courbe de puissance
```

Pour trouver `device_gid`, exécuter:

```
python list_devices.py
```

## Exécution

Boucle de surveillance:

```
python washing_monitor.py
```

Lecture unique (debug):

```
python washing_monitor.py --once
```

Mode simulation (sans requêtes cloud): mettre `simulate: true` dans `config.yaml` (génère une courbe typique: montée, plateau, chute).

## Notifications

Modes implémentés:
- print: simple affichage console
- toast: notification Windows (win10toast)
- webhook: envoi POST JSON `{"event":"cycle_finished","device_gid":...,"energy_Wh":...}`

Configurer le mode via `config.yaml`.

## Sécurité

Le mot de passe Emporia est chargé via `.env` (ne pas le commiter). Ajoutez un `.gitignore` si nécessaire.

## Limitations

API non-officielle sujette à changements. Gérer les erreurs réseau et throttling (sleep progressif déjà prévu basique).

## Licence

Projet personnel / éducatif.

