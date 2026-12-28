"""PCs without a strong NVIDIA card: AMD, Intel, a GTX 10, two cards, a small or full one, half of NVIDIA's libraries, a broken driver. All of it with stand-ins.

    python lab/pc_gpu_test.py
"""
from here import LAB, ROOT
import json, os, subprocess, sys, tempfile, types, winreg
from pathlib import Path
from unittest import mock
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import configure, doctor, ears, light, media, parts, pc, system
Fake = types.SimpleNamespace
good = bad = 0
HOME = Path(tempfile.mkdtemp(prefix="terppilot-gpu-"))


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def attempt(do):
    try: return do()
    except Exception as e: return e


# ---- hearing ----------------------------------------------------------------
class Whisper:
    """As CTranslate2 does it on a card: a kind of number that it cannot count in is refused, and so is a model that does not fit."""
    can, made, full = {"float32", "float16", "int8_float16", "int8_float32"}, [], False
    def __init__(self, name, device, compute_type, cpu_threads=0, local_files_only=False):
        Whisper.made.append((name, device, compute_type)); Whisper.path = os.environ["PATH"]; self.model = Fake(device=device)
        if device == "cuda" and compute_type not in Whisper.can: raise ValueError(f"Requested {compute_type} compute type, but the target device or backend do not support efficient {compute_type} computation.")
    def transcribe(self, sound, **k): return iter(()), None
    def encode(self, features): return features


def hears(can, libraries=("cudnn_ops64_9.dll",), torch=None, nvidia=None, its=None, here=("distil-large-v3", "base.en"), **how):
    """What ears.load() makes on a PC with a card that can do this, and these of NVIDIA's libraries on its PATH."""
    import ctranslate2
    folder = Path(tempfile.mkdtemp(dir=HOME)); [(folder / x).write_bytes(b"") for x in libraries]
    Whisper.can, Whisper.made = can, []
    def download(name, local_files_only):
        if name in here: return name
        raise OSError("not here")
    at = dict(torch=torch, nvidia=nvidia, ctranslate2=its); spec = lambda name: Fake(submodule_search_locations=[str(at[name])]) if at.get(name) else None
    with mock.patch.object(light, "whisper", lambda part="": Fake(WhisperModel=Whisper, download_model=download)), mock.patch.object(ears.importlib.util, "find_spec", spec), \
         mock.patch.object(ctranslate2, "get_supported_compute_types", lambda *a: can), mock.patch.dict(os.environ, PATH=str(folder)):
        return attempt(lambda: ears.load(**how)), list(Whisper.made)


new, gtx10, gtx9 = {"float32", "float16", "int8", "int8_float16", "int8_float32"}, {"float32", "int8", "int8_float32"}, {"float32"}
m, made = hears(new); check("a new card hears in float16, as before", made == [("distil-large-v3", "cuda", "float16")], (m, made))
m, made = hears(gtx10); check("a GTX 10 hears as well, in what it can do", made == [("distil-large-v3", "cuda", "int8_float32")], (m, made))
m, made = hears(gtx9); check("an older one leaves it to the processor, and it is known why", made[-1] == ("base.en", "cpu", "int8") and "compute type" in getattr(m, "why", ""), (m, made))
m, made = hears(new, libraries=("cublas64_12.dll",)); check("the CUDA Toolkit without cuDNN: the card is not even tried, because that would end the program", made == [("base.en", "cpu", "int8")] and "cuDNN" in getattr(m, "why", ""), (m, made))
(HOME / "torch/lib").mkdir(parents=True); (HOME / "nvidia/cudnn/bin").mkdir(parents=True); (HOME / "nvidia/cudnn/bin/cudnn_ops64_9.dll").write_bytes(b"")
m, made = hears(new, (), torch=HOME / "torch", nvidia=HOME / "nvidia"); check("a torch for the processor only does not hide NVIDIA's own packages", made[-1][1] == "cuda" and str(HOME / "nvidia") in Whisper.path, (m, made, Whisper.path))
m, made = hears(new, (), its=HOME / "nvidia/cudnn/bin"); check("cuDNN in the speech program's own folder, where people copy it by hand: the card hears, as before", made == [("distil-large-v3", "cuda", "float16")], (m, made))
m, made = hears(new, device="cpu"); check("switched off, the card is left alone", made == [("base.en", "cpu", "int8")], made)
m, made = hears(new, device="cpu", other=True, here=("large-v3-turbo",)); check("switched off, and the only model for other languages is the large one: that one, on the processor", made == [("large-v3-turbo", "cpu", "int8")], (m, made))

# ---- the words of a video ---------------------------------------------------
word = Fake(start=.1, end=.5, word=" hello"); part = Fake(no_speech_prob=0, text="hello", words=[word], end=.5)


def subtitles(device, full):
    asked = []
    def load(use="auto", device="auto", other=False): asked.append(device); return device
    class Pipe:
        def __init__(self, model): self.model = model
        def transcribe(self, sound, **k):
            def go():
                yield part
                if self.model != "cpu" and full: raise RuntimeError("CUDA failed with error out of memory")
            return go(), None
    with mock.patch.object(ears, "load", load), mock.patch.object(light, "whisper", lambda part="": Fake(BatchedInferencePipeline=Pipe)), mock.patch.object(media, "tell", lambda part: None), \
         mock.patch.object(media.subprocess, "run", lambda *a, **k: Fake(stdout=bytes(32000))):
        return attempt(lambda: media.hear(dict(src="x.mp4", keep=[[0, 1]], words=True, tongue="en", device=device))["words"]), asked


hello = [(.1, .5, "hello")]
check("subtitles on a card with room", subtitles("auto", False) == (hello, ["auto"]), subtitles("auto", False))
check("the card is full in the middle of it: the processor does it, and no word comes twice", subtitles("auto", True) == (hello, ["auto", "cpu"]), subtitles("auto", True))
check("hearing on the card is switched off: subtitles keep to it", subtitles("cpu", True) == (hello, ["cpu"]), subtitles("cpu", True))
job = media.Job.__new__(media.Job); began = []
def start(line, **k): began.append(json.loads(line[-1])); return Fake(stdout=iter([b'{"out": {}}\n']), wait=lambda: 0)
job.start, job.note, job.check = start, lambda *a: None, lambda: None
with mock.patch.object(parts, "NOW", dict(parts.read("none"), ears=dict(use="auto", device="cpu"))): attempt(lambda: job.helper("hear", {}, ""))
check("the helper is told so", began and began[0].get("device") == "cpu", began)

# ---- the picture of a video -------------------------------------------------
# What ffmpeg 9 writes without NVIDIA's library. Each part of it runs in a thread of its own, so the lines about the sound come last on about every other try
V, A, X = "[vost#0:0/h264_nvenc @ 0000021f55c71612] [enc:h264_nvenc @ 0000021f55c71611]", "[aost#0:1/aac @ 0000021f55c71614] [enc:aac @ 0000021f55c71615]", "[fc#0 @ 0000021f55c7161f]"
ends = lambda x: [f"{x} Could not open encoder before EOF", f"{x.split(' [')[0]} Task finished with error code: -22 (Invalid argument)", f"{x.split(' [')[0]} Terminating thread with return code -22 (Invalid argument)"]
SAID = "\n".join(["[h264_nvenc @ 0000021f55c71610] Cannot load nvcuda.dll", f"{V} Error while opening encoder - maybe incorrect parameters such as bit_rate, rate, width or height.", f"{X} Error sending frames to consumers: Operation not permitted",
                  f"{X} Task finished with error code: -1 (Operation not permitted)", *ends(V), *ends(A), "[out#0/mp4 @ 0000021f55c7161e] Nothing was written into output file, because at least one of its streams received no packets.", ""])


def encoded(said):
    lines = []
    def start(line, stderr, **k):
        lines.append(line); card = "h264_nvenc" in line
        if card: stderr.write(said.encode())
        return Fake(stdout=iter(()), wait=lambda: int(card))
    job.start = start
    return attempt(lambda: media.Media.encode(job, ["-i", "a.mp4"], "[0:v]null[v]", True, ["-cq", "19", "-b:v", "0"], HOME / "out.mp4", HOME, 5)), [x[x.index("-c:v") + 1] for x in lines]


r, used = encoded(SAID); check("no NVIDIA card: the processor makes the video, also when ffmpeg speaks of the sound last", r is None and used == ["h264_nvenc", "libx264"], (r, used))
r, used = encoded("[in#0] Invalid data found when processing input\n"); check("a broken file is not tried again", isinstance(r, RuntimeError) and "Invalid data" in str(r) and used == ["h264_nvenc"], (r, used))
r, used = encoded(f"{V} Error submitting a packet to the muxer: No space left on device\n[out#0/mp4 @ 0000021f55c7161e] Error muxing a packet\n"); check("a full disk is not filled a second time by the processor", isinstance(r, RuntimeError) and "No space" in str(r) and used == ["h264_nvenc"], (r, used))

# ---- how much the card has --------------------------------------------------
GB = 2 ** 30


def cards(smi, others):
    """configure.largest() with this from nvidia-smi and these in Windows' list, the way each driver writes them there."""
    def run(*a, **k):
        if isinstance(smi, Exception): raise smi
        return Fake(stdout=smi)
    class Key:
        def __init__(self, has): self.has = has
        def __enter__(self): return self
        def __exit__(self, *a): pass
    def key(root, path, *a):
        n = int(path[-4:])
        if n >= len(others): raise FileNotFoundError(path)
        return Key(others[n])
    def value(k, name):
        if name == "DriverDesc": return "AMD Radeon", 1
        if k.has is None: raise FileNotFoundError(name)
        return k.has, 11
    with mock.patch.object(subprocess, "run", run), mock.patch.object(winreg, "OpenKey", key), mock.patch.object(winreg, "QueryValueEx", value): return attempt(configure.largest)


for name, smi, others, want in (("one NVIDIA card", "24576\n", [], 24), ("a small one in the first slot, a large one in the second", "2048\n24564\n", [], 24), ("the first does not say", "[N/A]\n8192\n", [], 8),
                                ("AMD with 24 GB", FileNotFoundError(2, "nvidia-smi"), [512 * 2 ** 20, 24 * GB - 2 ** 24], 24), ("Intel Arc, written as bytes", FileNotFoundError(2, "nvidia-smi"), [(16 * GB).to_bytes(8, "little")], 16),
                                ("Intel's graphics in the processor", FileNotFoundError(2, "nvidia-smi"), [128 * 2 ** 20, None], 0), ("a laptop with both: the model runs on NVIDIA's", "4096\n", [128 * 2 ** 20, 4 * GB], 4),
                                ("a broken driver", "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.\n", [None], 0), ("nvidia-smi hangs", subprocess.TimeoutExpired("nvidia-smi", 10), [], 0)):
    seen = cards(smi, others); check(f"memory of the card: {name}", seen == want, seen)

# ---- the health check -------------------------------------------------------
def advice(why, libraries, gb):
    """What doctor.ears() says after the processor did it, on a PC with an NVIDIA card."""
    root = Path(tempfile.mkdtemp(dir=HOME)); (root / "src").mkdir(); (root / "src/ears.py").write_text(f"import types\ndef load(*a): return types.SimpleNamespace(model=types.SimpleNamespace(device='cpu'), why={why!r})\n")
    if libraries: (root / ".venv/Lib/site-packages/nvidia/cudnn").mkdir(parents=True)
    doctor.rows.clear(); doctor.SHORT = True
    with mock.patch.object(doctor, "HERE", root / "src"), mock.patch.object(doctor.shutil, "which", lambda x: x), mock.patch.object(configure, "card", lambda: gb):
        doctor.ears(dict(ears=dict(use="auto", device="auto"), voice=dict(use="local"), brain=dict(use="claude")))
    return [(r["name"], r["seen"], r["fix"], r["needed"]) for r in doctor.rows[1:]]


r = advice("out of memory", True, 8); check("everything is installed and the card still does not hear: why, and no advice to install it again", len(r) == 1 and r[0][1] == "out of memory" and "-Gpu on" not in r[0][2] and not r[0][3], r)
r = advice("cuDNN", False, 8); check("8 GB and nothing installed: it can be switched on", len(r) == 1 and "-Gpu on" in r[0][2], r)
r = advice("cuDNN", False, 2); check("2 GB: no advice to fetch 1.3 GB for a card on which the model does not fit", r == [], r)
with mock.patch.object(doctor.subprocess, "run", lambda *a, **k: Fake(stdout="NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.\n")), mock.patch.object(doctor.shutil, "which", lambda x: x), mock.patch.object(doctor, "screens", str), \
     mock.patch.object(doctor, "registry", lambda key, *names: ["x"] * len(names)):
    r = attempt(doctor.this_pc)
check("a broken driver is named in the report", isinstance(r, list) and "Graphics: nvidia-smi does not answer" in r, r)


# ---- "how is my graphics card" ----------------------------------------------
class Nvml(types.ModuleType):
    NVMLError = OSError
    def __init__(self, *sizes): super().__init__("pynvml"); self.sizes = sizes
    def nvmlInit(self):
        if not self.sizes: raise OSError("NVML Shared Library Not Found")
    def nvmlDeviceGetCount(self): return len(self.sizes)
    def nvmlDeviceGetHandleByIndex(self, i): return i
    def nvmlDeviceGetMemoryInfo(self, i): return Fake(total=self.sizes[i] * GB, used=GB)
    def nvmlDeviceGetUtilizationRates(self, i): return Fake(gpu=10 * i + 5)
    def nvmlDeviceGetTemperature(self, i, kind): return 50
    def nvmlDeviceGetProcessUtilization(self, i, since): return []


def told(*sizes):
    with mock.patch.dict(sys.modules, pynvml=Nvml(*sizes)): return attempt(lambda: system.System.graphics(Fake(card=lambda: system.System.card(Fake(most=lambda *a: [])))))


r = told(2, 24); check("of two cards the large one is told about", "15 percent" in str(r) and "of 24 gigabytes" in str(r), r)
r = told(); check("AMD or Intel: which cards it can read, and where to look instead", isinstance(r, pc.Trouble) and "NVIDIA" in str(r) and "Task Manager" in str(r), r)
print(f"{good}/{good + bad}"); sys.exit(bad > 0)
