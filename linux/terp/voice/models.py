"""The speech models: what there is, what is here, and fetching one after the user said yes. Nothing is downloaded by itself.

They come from the releases of sherpa-onnx on GitHub, and each file is checked against the size and the SHA-256 that stand here.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import tarfile
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .. import core

FROM = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
MB = 1_000_000


@dataclass(frozen=True)
class Model:
    use: str                            # vad, stop, ears, voice
    title: str                          # for the settings window and the installer
    size: int                           # bytes to download
    sha256: str
    path: str                           # behind FROM
    kind: str                           # how sherpa-onnx is told to load it
    languages: tuple[str, ...] = ("en",)
    licence: str = ""


EU = tuple("en de es fr it pt nl pl ru uk cs sk sl hr bg da sv fi et lv lt hu ro el mt".split())
CATALOG: dict[str, Model] = {
    "vad": Model("vad", "Tells a voice from other sounds", 643854, "9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6", "asr-models/silero_vad.onnx", "file", (), "MIT"),
    "stop": Model("stop", "Hears the word stop at once, English", 17626723, "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a", "kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2", "keyword", ("en",), "Apache-2.0"),
    "parakeet": Model("ears", "Best for English", 482423982, "32138e576b4f074155bb3c51f3a7c242c741948b5fce2c6e670cfbf43ccd4775", "asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2", "nemo", ("en",), "CC-BY-4.0"),
    "parakeet-many": Model("ears", "25 European languages", 488140948, "45894326b0394a80b928be7f80dad937e94275acd0ebbd8de356c95f4d539f9d", "asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2", "nemo", EU, "CC-BY-4.0"),
    "moonshine-base": Model("ears", "English, half the size", 250807309, "21870cecaa2e44e4e2bf63e02d1072bed183ccd10284871353bd9d24dad14e5e", "asr-models/sherpa-onnx-moonshine-base-en-int8.tar.bz2", "moonshine", ("en",), "MIT"),
    "moonshine-tiny": Model("ears", "English, for a small or old PC", 107600538, "d5fe6ec4334fef36255b2a4010412cad4c007e33103fec62fb5d17cad88086f2", "asr-models/sherpa-onnx-moonshine-tiny-en-int8.tar.bz2", "moonshine", ("en",), "MIT"),
    "lessac": Model("voice", "American, clear", 67230653, "9e3febfacf0abf4270172d2958bcec246032b7e88efc2720840cc80c93de334e", "tts-models/vits-piper-en_US-lessac-medium.tar.bz2", "piper", ("en",), "see its MODEL_CARD"),
    "ryan": Model("voice", "American, deeper", 67213100, "c546af78b6395b4e7c4ce1ed899438b64426a362f5d4ec5fecd090ded9ad7505", "tts-models/vits-piper-en_US-ryan-medium.tar.bz2", "piper", ("en",), "see its MODEL_CARD"),
    "amy": Model("voice", "American, quickest", 67095344, "c70f5284a09a7fd4ed203b39b2ff51cac1432b422b852eb647b481dade3cf639", "tts-models/vits-piper-en_US-amy-low.tar.bz2", "piper", ("en",), "see its MODEL_CARD"),
    "alba": Model("voice", "Scottish", 67212349, "fcd45962906933eec4431d3688f7d74aaac8713c87c6717f91fd3b23463aa1a1", "tts-models/vits-piper-en_GB-alba-medium.tar.bz2", "piper", ("en",), "see its MODEL_CARD"),
    "kokoro": Model("voice", "Natural, but slow: only for a very fast PC", 103248205, "c9f0dd393615805b0bab050c340834d5e684e732aec91c0e860cd30e982c08bd", "tts-models/kokoro-int8-en-v0_19.tar.bz2", "kokoro", ("en",), "Apache-2.0"),
    "thorsten": Model("voice", "German", 67214254, "50487d9c95fdf2191f31d2588569381063ba1591dcd4c7d4bdd30f12b2191714", "tts-models/vits-piper-de_DE-thorsten-medium.tar.bz2", "piper", ("de",), "see its MODEL_CARD"),
    "davefx": Model("voice", "Spanish", 67184952, "a3f6beb54a9cb893279f72978a22f807a4d9fc9c7848157b524d5cc7b7f58b22", "tts-models/vits-piper-es_ES-davefx-medium.tar.bz2", "piper", ("es",), "see its MODEL_CARD"),
    "siwis": Model("voice", "French", 67207459, "375909aa30842b3a4efa10b1beb1d761af792960ae6873b4d53889f96c66195b", "tts-models/vits-piper-fr_FR-siwis-medium.tar.bz2", "piper", ("fr",), "see its MODEL_CARD"),
}


def choices(use: str) -> dict[str, tuple[str, int]]:
    """{name: (title, bytes to download)}, the usual one first."""
    return {k: (m.title, m.size) for k, m in CATALOG.items() if m.use == use}


def place(what: str = "") -> Path:
    """TERPPILOT_MODELS is another folder with the same things in it, for tests and for a PC with several users."""
    at = Path(os.environ.get("TERPPILOT_MODELS") or core.folder("data") / "models")
    return at / (what + ".onnx" if what and CATALOG[what].kind == "file" else what)


def have(what: str) -> bool:
    at = place(what)
    return at.is_file() or (at / ".whole").is_file()


def installed(use: str) -> list[str]:
    return [k for k, m in CATALOG.items() if m.use == use and have(k)]


def find(what: str, *patterns: str) -> str:
    """A file of a model, whatever its name is exactly. The small int8 one comes first."""
    for p in patterns:
        if got := sorted(place(what).glob(p)):
            return str(got[0])
    raise FileNotFoundError(f"{what}: {patterns[0]} is missing")


def fetch(what: str, progress: Callable[[int, int], None] = lambda done, total: None, stop: Callable[[], bool] = lambda: False) -> Path:
    """Downloads one model and puts it in its place, whole or not at all. progress(bytes so far, all). Raises core.Trouble, or core.Halt if stop() says so."""
    m, at = CATALOG[what], place(what)
    if have(what):
        return at
    at.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if shutil.disk_usage(at.parent).free < 3.2 * m.size + 200 * MB:
        raise core.Trouble(f"there is not enough room on the disk: {what} needs {round((3.2 * m.size + 200 * MB) / MB)} MB while it is unpacked")
    with tempfile.TemporaryDirectory(dir=at.parent, prefix=".coming-") as tmp:
        got, done, sums = Path(tmp) / "got", 0, hashlib.sha256()
        try:
            with urllib.request.urlopen(urllib.request.Request(FROM + m.path, headers={"User-Agent": "TerpPilot"}), timeout=30) as r, open(got, "wb") as f:
                while block := r.read(1 << 18):
                    if stop():
                        raise core.Halt()
                    done += len(block)
                    if done > m.size:
                        break
                    f.write(block)
                    sums.update(block)
                    progress(done, m.size)
        except (OSError, ValueError) as e:
            raise core.Trouble(f"{what} could not be downloaded: {getattr(e, 'reason', None) or e}") from e
        if done != m.size or sums.hexdigest() != m.sha256:
            raise core.Trouble(f"what was downloaded for {what} is not the file that was expected, so I threw it away")
        if m.kind == "file":
            os.replace(got, at)
            return at
        out = Path(tmp) / "out"
        out.mkdir()
        try:
            unpack(got, out, stop)
        except (OSError, tarfile.TarError, EOFError) as e:
            raise core.Trouble(f"{what} could not be unpacked: {e}") from e
        (out / ".whole").write_text(m.sha256)
        if at.exists():                 # half of it, from somebody else
            os.rename(at, Path(tmp) / "old")
        os.rename(out, at)
    return at


def unpack(archive: Path, out: Path, stop: Callable[[], bool] = lambda: False) -> None:
    """Without the folder that everything is in, and without what only other programs need. Only plain files."""
    with tarfile.open(archive, "r:bz2") as t:
        for x in t:
            if stop():
                raise core.Halt()
            parts = [p for p in x.name.split("/") if p not in ("", ".")][1:]
            if not x.isfile() or not parts or ".." in parts or parts[0] in ("test_wavs", "espeak-ng-data"):
                continue
            to = out.joinpath(*parts)
            to.parent.mkdir(parents=True, exist_ok=True)
            with t.extractfile(x) as a, open(to, "wb") as b:
                shutil.copyfileobj(a, b, 1 << 18)


def remove(what: str) -> None:
    at = place(what)
    shutil.rmtree(at) if at.is_dir() else at.unlink(missing_ok=True)


if __name__ == "__main__":              # python -m terp.voice.models             what there is
    import sys                          # python -m terp.voice.models vad parakeet lessac
    for k, m in CATALOG.items() if len(sys.argv) < 2 else ():
        print(f"{'here' if have(k) else '    '}  {k:15} {m.use:6} {m.size / MB:5.0f} MB  {m.title}")
    for k in sys.argv[1:]:
        if k not in CATALOG:
            sys.exit(f"There is no model called {k}.")
        try:
            fetch(k, lambda done, total: print(f"\r{k}: {done * 100 // total}% of {total / MB:.0f} MB", end="", flush=True))
        except (core.Trouble, core.Halt) as e:
            sys.exit(f"\n{e or 'Stopped.'}")
        print(f"\r{k}: here" + " " * 20)
