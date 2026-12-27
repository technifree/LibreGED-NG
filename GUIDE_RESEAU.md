# LibreGED NG 0.4.1 — Installation et sécurité réseau

## Avant de commencer

Le mode autonome fonctionne sans Internet et reste limité à la boucle locale. Il n'exige pas un certificat TLS ni un mot de passe LibreGED supplémentaire. Protégez votre session du système d'exploitation. En mode réseau, un seul moteur LibreGED gère les documents, les comptes et la base SQLite. Les documents peuvent se trouver sur le NAS ; la base SQLite doit rester sur un stockage local au moteur. Ne partagez pas le dossier de données via SMB ou NFS. N'exposez pas directement le port LibreGED sur Internet ; la version 0.4.1 ne constitue pas un audit de sécurité exhaustif.

## Créer un profil réseau avec l'assistant

1. Sur le serveur, préparez un dossier de données et une bibliothèque distincts, accessibles par le compte système qui exécute LibreGED. Ne placez jamais les clés privées dans les documents. Conservez une sauvegarde indépendante.
2. Préparez un nom DNS qui pointe vers l'adresse privée du serveur (par exemple `ged.maison.example`, à remplacer par votre nom réel). Configurez votre DNS local ou votre routeur. Un nom inventé n'est pas résolu automatiquement.
3. Préparez un certificat PEM avec sa chaîne intermédiaire si nécessaire et sa clé privée PEM correspondante. Le certificat doit couvrir le nom exact utilisé par les clients. Utilisez un certificat délivré par une autorité déjà reconnue par leurs systèmes et navigateurs. Pour un domaine public que vous contrôlez, une validation DNS auprès d'une autorité publique peut être possible sans publier LibreGED sur Internet ; la délivrance et le renouvellement sont externes à cette version. Un nom local arbitraire ou une adresse IP privée ne permet pas, en général, d'obtenir un tel certificat public. Une autorité privée implique de configurer la confiance sur les appareils clients. Ne désactivez pas la vérification TLS. Ne partagez jamais la clé privée avec les clients.
4. Lancez `DEMARRAGE_LOCAL.sh` (Linux), `DEMARRAGE_LOCAL.bat` (Windows) ou `DEMARRAGE_LOCAL.command` (macOS), avec un nouveau dossier `--data` si nécessaire. Sur un serveur sans interface graphique, utilisez le mode historique décrit plus bas ; l'assistant Web est accessible seulement en local sur le serveur.
5. Dans l'assistant, sélectionnez **Sur mon réseau**, choisissez la bibliothèque et un mot de passe administrateur de 12 à 256 caractères, renseignez le nom DNS et les chemins PEM. L'assistant vérifie la paire certificat/clé, mais ne peut pas garantir la confiance côté client.
6. Autorisez le port TCP configuré (8765 par défaut) uniquement depuis le réseau local de confiance dans le pare-feu. Ne créez pas de redirection Internet sur votre routeur.
7. Ouvrez `https://VOTRE-NOM:8765/` depuis un poste client. Le navigateur doit reconnaître le certificat sans avertissement. Connectez-vous avec `admin` et créez les comptes individuels et leurs droits.

Le mode réseau géré ne permet pas la désactivation de TLS. Le certificat est lu au démarrage : après renouvellement, redémarrez LibreGED pour le charger. Une installation historique peut explicitement autoriser HTTP avec `--allow-insecure-lan` ; ce mode transmet les données et identifiants en clair et n'est pas recommandé. Le Companion refuse HTTP en réseau.

## Vérifier l'accès depuis un poste client

Dans un terminal sur le poste client, si Python est disponible :

```bash
python3 diagnostic_reseau.py https://VOTRE-NOM:8765/
```

Le diagnostic vérifie la résolution du nom, la connexion TLS avec validation du nom et de la confiance, puis la réponse de LibreGED. Il n'envoie aucun identifiant. Le navigateur peut utiliser un magasin de certificats différent de Python ; vérifiez également la connexion dans le navigateur. En cas d'échec DNS, vérifiez l'adresse sur le réseau. En cas d'échec TLS, vérifiez le nom, les dates, la chaîne de certificats et l'autorité de confiance. En cas de refus d'hôte, vérifiez le nom configuré dans LibreGED. Si le serveur ne répond pas, vérifiez le port et le pare-feu.

## Modifier le mot de passe administrateur

Pour un profil réseau créé par l'assistant, connectez-vous comme `admin`, ouvrez **Mon profil**, renseignez le mot de passe actuel et deux fois le nouveau (12 caractères au minimum). Les sessions administrateur existantes sont révoquées. Reconnectez-vous. Le hachage est mis à jour dans `profile.json` de manière atomique. Conservez vos sauvegardes de profil de façon protégée ; restaurer un ancien profil restaure aussi son ancien mot de passe.

Pour le mode historique, le mot de passe reste défini par `LIBREGED_PASSWORD` ou la saisie au démarrage. Il est haché par le moteur au démarrage, mais n'est pas migré automatiquement vers un profil géré. Les variables d'environnement doivent elles-mêmes être protégées. Modifiez le secret du service sur le serveur et redémarrez le moteur.

## Récupération du mot de passe (profil réseau géré)

Arrêtez le moteur, puis, sur le serveur et avec le compte système autorisé :

```bash
python3 server.py --installed --data /CHEMIN/DU/PROFIL --reset-admin-password
```

Saisissez le nouveau mot de passe deux fois ; il n'est pas affiché et ne doit pas figurer dans la commande. Redémarrez le moteur habituel. Aucun compte secondaire, document ou métadonnée n'est supprimé. La procédure refuse de fonctionner si une instance utilise le même profil. Elle ne s'applique pas au mode historique (voir ci-dessus). Limitez l'accès au dossier de données et aux droits du compte système : la récupération locale dépend de cette protection.

## Protection des connexions et journal

Huit tentatives échouées par adresse IP dans une fenêtre de cinq minutes entraînent un refus temporaire. Douze échecs administrateur, toutes adresses confondues, déclenchent également une limitation pendant la fenêtre en cours. Les comptes secondaires conservent leur mécanisme de verrouillage individuel. Les compteurs globaux sont en mémoire et ne survivent pas au redémarrage. Sur un réseau partagé, une attaque peut temporairement bloquer les connexions administrateur légitimes ; ne publiez pas directement le service sur Internet. Les en-têtes transmis par un proxy ne sont pas utilisés pour déterminer l'adresse IP du client ; un proxy peut donc regrouper les clients sous une seule adresse.

Les connexions acceptées, échecs, limitations, déconnexions, modifications de mot de passe et autres événements de gestion sont consignés dans `libreged.log` du dossier de données. Le journal est local, rotatif et ne doit pas être publié. Il peut contenir des noms de comptes, adresses IP et chemins de documents.

## Installation serveur historique

Conservez votre unité systemd et ses chemins actuels. Pour autoriser un nom DNS précis, ajoutez `--hostname VOTRE-NOM` à la commande existante. Exemple de syntaxe, à adapter, pour un serveur avec certificat existant :

```bash
python3 server.py --network --no-browser --root /CHEMIN/DOCUMENTS --data /CHEMIN/DONNEES --port 8765 --hostname ged.votre-domaine.fr --https-cert /CHEMIN/certificat.pem --https-key /CHEMIN/cle.pem
```

L'option `--hostname` accepte un seul nom DNS ou une IPv4 privée et conserve l'accès par boucle locale. Sans cette option, le comportement historique d'autorisation des IP privées est conservé. Ne migrez pas votre serveur de production sans sauvegarde et recette.

## Recette isolée

Les tests automatisés créent un certificat éphémère et une bibliothèque fictive. Pour répéter le test sur Linux (OpenSSL et Python nécessaires) :

```bash
python3 -m unittest discover -s tests -p 'test_network*.py'
python3 tests/smoke_first_setup_linux.py
```

Le diagnostic accepte `--ca-test /chemin/certificat.pem` pour une recette isolée avec une autorité explicitement choisie. Ce paramètre ne désactive pas la validation du nom ni la vérification du certificat ; il ne remplace pas un certificat reconnu en production. La recette réelle depuis les appareils clients avec le vrai DNS et un certificat reconnu reste nécessaire. La validation Windows et macOS, l'obtention automatique de certificats, leur renouvellement et l'audit exhaustif de sécurité restent à effectuer.
