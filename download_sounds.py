from pathlib import Path
from urllib.request import urlopen
import soundfile as sf
import io

BASE_URL = "https://raw.githubusercontent.com/samblenny/web-midi-drumkit/main/samples"

SAMPLES = {
    "kick.wav": "drum_heavy_kick.flac",
    "snare.wav": "drum_snare_hard.flac",
    "hihat_closed.wav": "drum_cymbal_closed.flac",
    "hihat_open.wav": "drum_cymbal_open.flac",
    "tom.wav": "drum_tom_mid_hard.flac",
    "crash.wav": "drum_cymbal_soft.flac",
    "ride.wav": "drum_cymbal_soft.flac",
}

OUTPUT_DIR = Path("sounds")
OUTPUT_DIR.mkdir(exist_ok=True)


def download_and_convert(output_name, source_name):
    url = f"{BASE_URL}/{source_name}"

    print(f"[DOWNLOAD] {source_name}")

    with urlopen(url) as response:
        data = response.read()

    audio, sample_rate = sf.read(io.BytesIO(data), dtype="float32")

    output_path = OUTPUT_DIR / output_name
    sf.write(output_path, audio, sample_rate)

    print(f"[OK] {output_path}")


def main():
    success = 0
    errors = 0

    for output_name, source_name in SAMPLES.items():
        try:
            download_and_convert(output_name, source_name)
            success += 1
        except Exception as e:
            print(f"[ERREUR] {output_name}: {e}")
            errors += 1

    print()
    print(f"{success} sample(s) prêt(s) dans {OUTPUT_DIR.resolve()}, {errors} erreur(s).")


if __name__ == "__main__":
    main()
