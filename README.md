# Electronic Drum DIY — Baguettes Arduino Nano + MPU6050

Application desktop Python qui transforme **deux baguettes** (Arduino Nano +
MPU6050 chacune) en batterie électronique à faible latence.

```
MPU6050 → Nano → USB Serial → PC → parsing → détection → vélocité → audio
```

## Fonctionnalités

- Communication série robuste : identification automatique LEFT/RIGHT,
  reconnexion automatique, tolérance aux déconnexions et aux trames corrompues
- Détection de frappe par magnitude d'accélération calibrée (insensible aux
  rotations pures) avec anti-rebond, peak-hold et filtrage
- Vélocité 0–127 paramétrable (seuil, sensibilité, vélocités min/max,
  temps de retrigger, lissage)
- Moteur audio basse latence (sounddevice/PortAudio) : samples préchargés en
  RAM, polyphonie, anti-clic, limiteur
- Kits de samples multi-configurations, mapping baguette → instrument
- Calibration assistée (offsets + bias gyro, sauvegardés)
- Mode simulation complet sans matériel
- Monitoring temps réel (Hz, latence, voix, frames corrompues)
- Tests unitaires

## Matériel

| Baguette | Composants |
|----------|------------|
| Gauche   | 1 × Arduino Nano, 1 × MPU6050 |
| Droite   | 1 × Arduino Nano, 1 × MPU6050 |

### Câblage MPU6050 → Nano (identique pour les deux)

| MPU6050 | Nano |
|---------|------|
| VCC     | 5V   |
| GND     | GND  |
| SDA     | A4   |
| SCL     | A5   |

Adresse I2C 0x68 (broche AD0 à GND).

### Programmation des Nano

1. Arduino IDE → gestionnaire de bibliothèques : installer **Adafruit MPU6050**
   (installe aussi *Adafruit Unified Sensor*).
2. Ouvrir `arduino/nano_left.ino`, téléverser sur le Nano de la baguette gauche.
3. Ouvrir `arduino/nano_right.ino`, téléverser sur l'autre Nano.

Les deux sketches affichent `HELLO LEFT` / `HELLO RIGHT` au démarrage : le PC
identifie automatiquement quel port correspond à quelle baguette.

### Protocole série

```
L,ax,ay,az,gx,gy,gz\n      (baguette gauche)
R,ax,ay,az,gx,gy,gz\n      (baguette droite)
```

- 200 Hz, 115200 bauds, valeurs brutes int16
- accel : 16384 LSB/g (plage ±2 g) ; gyro : 131 LSB/(°/s) (plage ±250 °/s)
- sans timestamp : le PC horodate à l'arrivée (moins de latence, pas de
  synchronisation d'horloge)

## Installation (Ubuntu / Linux)

```bash
sudo apt update
sudo apt install python3.11 python3.11-venv python3-pip \
                 libportaudio2 libsndfile1    # dépendances audio système

git clone <votre-fork-ou-copie> electronic_drum
cd electronic_drum

python3.11 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

python download_sounds.py     # samples CC0 depuis GitHub (Sonic Pi)
python main.py
```

Sous Windows : remplacer l'activation du venv par `.venv\Scripts\activate`
et installer Python depuis python.org (les bibliothèques binaires
sounddevice/soundfile/PySide6 s'installent via pip sans compilation).

## Utilisation

1. Brancher les deux Nano en USB, cliquer **CONNECT** (scan automatique).
2. Cliquer **START AUDIO**.
3. Cliquer **CALIBRATE**, laisser les baguettes immobiles ~1 s.
4. Frapper l'air avec les baguettes ! Par défaut : LEFT → snare, RIGHT → hi-hat.
5. Ajuster **SENSITIVITY** (seuil, sensibilité, retrigger) en direct.

### Mode simulation (sans matériel)

Bouton **SIMULATION: ON** : les deux baguettes sont émulées (bruit réaliste +
frappes aléatoires). Touches **L** / **R** = déclencher une frappe manuelle.

## Samples audio et licence

Téléchargés par `download_sounds.py` depuis le dépôt
[sonic-pi-net/sonic-pi](https://github.com/sonic-pi-net/sonic-pi)
(dossier `etc/samples`), licence **CC0 1.0 (domaine public)** —
utilisation libre y compris commerciale, sans attribution requise.
Détail dans `sounds/CREDITS.txt`. Pour utiliser vos propres samples,
remplacez les fichiers WAV dans `sounds/` ou créez un kit dans `config/kits/`.

## Configuration

- `config/settings.json` : ports, audio, détection, mapping, calibration.
- `config/kits/<nom>.json` : association instrument → fichier WAV.
  Créez autant de kits que vous voulez, ils apparaissent dans l'interface.

## Architecture logicielle

```
electronic_drum/
├── main.py                  point d'entrée Qt
├── download_sounds.py       télécharge les samples CC0
├── arduino/                 sketches Nano (LEFT / RIGHT)
├── config/                  settings.json + kits/
├── sounds/                  samples WAV (générés par download_sounds.py)
├── src/
│   ├── app_controller.py    orchestrateur + thread processeur
│   ├── serial_manager.py    découverte des ports, rôles LEFT/RIGHT
│   ├── serial_device.py     1 thread par port, reconnexion auto
│   ├── simulation.py        générateur de trames sans matériel
│   ├── sensor_parser.py     protocole "L,ax,ay,az,gx,gy,gz"
│   ├── calibration.py       offsets au repos
│   ├── hit_detector.py      machine à états de détection de frappe
│   ├── velocity.py          pic (g) → vélocité 0-127
│   ├── drum_mapper.py       baguette → instrument
│   ├── drum_kit.py          kits de samples
│   ├── audio_engine.py      sounddevice + mixage numpy temps réel
│   └── config_loader.py     persistance JSON
├── ui/                      fenêtre PySide6 + panneaux
└── tests/                   tests unitaires (unittest)
```

### Threads

| Thread | Rôle | Contrainte |
|--------|------|------------|
| UI (Qt) | affichage, rafraîchissement 30 Hz | ne lit qu'un snapshot verrouillé |
| serial:<port> ×2 | lecture série bloquante, parsing | pousse dans deque, jamais d'appel Qt |
| processor | calibration, détection, vélocité | appelle engine.play() (non bloquant) |
| PortAudio | callback audio | mixage numpy pur, aucune I/O, verrou µs |

### Latence

- Buffer audio 128 frames @ 44,1 kHz ≈ **2,9 ms** (PortAudio/ALSA ajoute
  quelques ms selon le pilote ; compter **~8–12 ms** de bout en bout)
- Transmission série : trame de ~20 octets à 200 Hz → retard moyen ~2,5 ms
- Détection : pic atteint en 5–20 ms selon la frappe
- Samples préchargés en RAM float32 : zéro I/O disque pendant le jeu

Réglages si le système craque (xruns) : augmenter `blocksize` à 256 dans
`config/settings.json`, ou baisser la fréquence d'échantillonnage.

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

## Dépannage

| Problème | Solution |
|----------|----------|
| Port non détecté | vérifier `dmesg` ; groupe `dialout` : `sudo usermod -aG dialout $USER` puis reconnexion |
| Audio ne démarre pas | `libportaudio2` installé ? périphérique par défaut valide ? voir `logs/app.log` |
| Aucun son | lancer `python download_sounds.py` ; vérifier `sounds/` ; bouton **START AUDIO** |
| Frappe non détectée | baisser *Hit threshold*, vérifier la calibration |
| Doubles déclenchements | augmenter *Retrigger* |
| Latence élevée | réduire les effets du bureau audio (PulseAudio/PipeWire), brancher en jack si possible |

Logs détaillés : `logs/app.log`.
# electronics-drum
