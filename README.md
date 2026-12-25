# Qwen to Blender · Atelier LAN

Contrôlez Blender sur un ordinateur du réseau local depuis un autre poste Windows ou Mac. Le contrôleur ouvre une interface en français dans le navigateur local. Ollama exécute Qwen sur le poste de contrôle. La station Blender calcule les rendus.

## Installation

1. Téléchargez le paquet de votre plateforme dans [Releases](https://github.com/yacinos09-cmd/Qwen-to-Blender/releases). Les [compilations](https://github.com/yacinos09-cmd/Qwen-to-Blender/actions) fournissent aussi les archives après validation.
2. Sur la station Blender, installez uniquement `atelier_blender.py` depuis le disque. Dans la vue 3D, ouvrez **N → Atelier**, vérifiez l’adresse IPv4 privée et démarrez le service.
3. Sur le contrôleur, extrayez le paquet puis ouvrez **Atelier.exe** ou **Atelier.app**. Les paquets ne sont pas certifiés par Microsoft ou Apple. Cliquez sur **Quitter** dans le tableau de bord pour arrêter le contrôleur.
4. Saisissez l’IP et la clé de session. Installez [Ollama](https://ollama.com/download) pour les fonctions IA, sélectionnez le modèle puis cliquez sur **Préparer**. Les poids absents sont téléchargés sur le contrôleur.

Les commandes manuelles fonctionnent sans Ollama. Pour exécuter directement les sources, utilisez Python 3.11 ou plus récent avec `python atelier.py` ou `python3 atelier.py`. Consultez le [guide complet](LIRE-MOI.txt) pour les réglages et limites.

## Réseau et projets

Utilisez un réseau privé de confiance. Les échanges sont authentifiés mais ne sont pas chiffrés. Limitez le TCP entrant 49731 au contrôleur et ne publiez pas ce port sur Internet. Travaillez sur une copie et vérifiez les actions proposées avant application.

