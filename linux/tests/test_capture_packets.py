"""Fake recorder transports, real Mic / Talk / Ears queues and Assistant command dispatch."""
import contextlib
import sys
import threading
from types import SimpleNamespace

import pytest

from test_voice import _capture_call
from terp.voice import ears, mic


# One 1.12 s packet with five voiced 32 ms windows, then quiet.
PACKET = b"\x00\x10" * (5 * ears.WINDOW) + bytes(30 * ears.WINDOW * 2)


@pytest.fixture
def call(monkeypatch):
    now = [100.]
    clock = SimpleNamespace(monotonic=lambda: now[0], time=lambda: now[0] + 1000)
    app, voice, desk, screen, brain, drain, say = _capture_call(monkeypatch, clock)
    monkeypatch.setattr(mic, "time", clock)
    monkeypatch.setattr(ears, "time", clock)
    monkeypatch.setattr(ears, "Gate", lambda: SimpleNamespace(talks=lambda w, top: (bool(w.any()), .1)))
    monkeypatch.setattr(ears, "spot", lambda _: None)
    monkeypatch.setattr(mic.Mic, "start", lambda self: setattr(self, "job", (threading.Event(), threading.current_thread())))
    app.talk()
    drain()
    voice.settings.update(echo="off", mode="talk")
    voice.ears.up = True
    voice._open()
    assert voice.mic.open
    now[0] += 2
    reads = []

    def decode():
        e = voice.ears
        queued = []
        while not e.sound.empty():
            queued.append(e.sound.get_nowait())
        packets = iter(queued)

        def get():
            return e.sound.get_nowait() if not e.sound.empty() else next(packets, (0, None))

        def answer(job, final):
            reads.append(final)
            job[1]("Open Calculator")

        e._listen(SimpleNamespace(get=get), SimpleNamespace(idle=False, put=answer))
        assert not getattr(e, "failed_to_tell", "")
        drain()
        assert not brain.asked
    return app, voice, desk, drain, now, decode, reads


def pipe(monkeypatch, stream, read, ready=lambda *_: ([7], [], [])):
    proc = SimpleNamespace(stdout=SimpleNamespace(fileno=lambda: 7), stderr=SimpleNamespace(closed=True), kill=lambda: None)
    with monkeypatch.context() as m:
        m.setattr(mic, "subprocess", SimpleNamespace(Popen=lambda *a, **k: proc, PIPE=-1, DEVNULL=-2))
        m.setattr(mic, "select", SimpleNamespace(select=ready))
        m.setattr(mic, "os", SimpleNamespace(read=lambda *_: read()))
        stream._program(stream.job[0], "arecord", "fixture")


@pytest.mark.parametrize("boundary", ["stop", "mute", "hangup", "ordinary"])
def test_read_in_flight(monkeypatch, call, boundary):
    app, voice, desk, drain, now, decode, reads = call
    old = voice.mic
    pending = [PACKET]

    def read():
        if not pending:
            return b""
        if boundary == "stop":
            app.stop()
        elif boundary == "mute":
            app.mute(True)
            app.mute(False)
        elif boundary == "hangup":
            app.hang_up()
            app.talk()
        drain()
        now[0] += 2
        return pending.pop()

    pipe(monkeypatch, old, read)
    decode()
    expected = int(boundary == "ordinary")
    assert (desk.did, reads) == (["open calculator"] * expected, [True] * expected)
    if boundary == "hangup":
        voice._open()
    now[0] += 2
    pipe(monkeypatch, voice.mic, iter([PACKET, b""]).__next__)
    decode()
    assert desk.did == ["open calculator"] * (expected + 1)


def test_retired_recorder_during_retry(monkeypatch, call):
    app, voice, desk, drain, now, decode, reads = call
    stream = voice.mic
    callbacks = []

    def deliver(callback):
        for i in range(0, len(PACKET), mic.BYTES):
            now[0] += .02
            callback(PACKET[i:i + mic.BYTES], mic.FRAME, SimpleNamespace(inputBufferAdcTime=0), None)

    @contextlib.contextmanager
    def capture(**options):
        callbacks.append(options["callback"])
        if len(callbacks) == 2:
            deliver(callbacks[0])
            deliver(callbacks[0])
        yield

    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(RawInputStream=capture))

    # The old stream times out, and the retry shares its parent Mic and stop event.
    def timeout(_):
        now[0] += mic.STUCK + .1
        return False

    end = SimpleNamespace(wait=timeout, is_set=lambda: False)
    stream._sounddevice(end, "sounddevice", "")
    stream._tell("retrying")
    now[0] += 1
    stream._sounddevice(end, "sounddevice", "")
    decode()
    assert (desk.did, reads, stream.trouble) == ([], [], "retrying")

    @contextlib.contextmanager
    def current(**options):
        deliver(options["callback"])
        yield

    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(RawInputStream=current))
    stream._sounddevice(end, "sounddevice", "")
    decode()
    assert (desk.did, reads, stream.trouble) == (["open calculator"], [True], "")


@pytest.mark.parametrize("boundary", ["stop", "hangup", "cancel"])
def test_queued_packets_after_restart(monkeypatch, call, boundary):
    app, voice, desk, drain, now, decode, reads = call
    if boundary == "cancel":
        app.hang_up()
        drain()
        source = object()
        app.key(True, source)
        drain()
        voice._open()
    old = voice.mic
    now[0] += 2
    pipe(monkeypatch, old, iter([PACKET, PACKET, b""]).__next__)
    if boundary == "stop":
        app.stop()
    elif boundary == "cancel":
        app.cancel_key(source)
    else:
        app.hang_up()
    drain()
    now[0] += 1
    app.talk()
    drain()
    voice._open()
    decode()
    assert not desk.did and not reads
    now[0] += 2
    pipe(monkeypatch, voice.mic, iter([PACKET, b""]).__next__)
    decode()
    assert desk.did == ["open calculator"]


def test_own_box_does_not_replay_after_stop(call):
    app, voice, desk, drain, now, decode, reads = call
    submitted = []
    app._request = lambda n: submitted.append((n.goal, app.open))
    app.said("Open Calculator")
    app.stop()
    app.hang_up()
    app.talk()
    drain()
    assert submitted == [("Open Calculator", True)]
    assert not app.waiting and not app.job
    voice._trouble("retrying", "")
    app.said("Open Files")
    drain()
    assert submitted == [("Open Calculator", True), ("Open Files", True)]
    voice._trouble("", "")
    drain()
    assert len(submitted) == 2


def test_partial_frame_does_not_prefix_the_next_command(monkeypatch, call):
    app, voice, desk, drain, now, decode, reads = call
    delivered = []
    monkeypatch.setattr(voice.ears, "feed", lambda data, at: delivered.append(data))
    chunks = iter([b"X" * 20, b"Y" * mic.BYTES, b""])
    polls = iter([False, True, False])

    def ready(*_):
        if next(polls):
            app.stop()
            drain()
        return [7], [], []

    pipe(monkeypatch, voice.mic, chunks.__next__, ready)
    assert delivered == [b"Y" * mic.BYTES]


@pytest.mark.parametrize("boundary", ["stop", "hangup", "cancel"])
def test_decoder_reply_crossing_restart(monkeypatch, call, boundary):
    app, voice, desk, drain, now, decode, reads = call
    if boundary == "cancel":
        app.hang_up()
        drain()
        source = object()
        app.key(True, source)
        drain()
        voice._open()
    e = voice.ears
    now[0] += 2
    pipe(monkeypatch, voice.mic, iter([PACKET, b""]).__next__)
    if boundary == "cancel":
        e.hold(False)

    def late(job, final):
        assert final
        reads.append(final)
        if boundary == "stop":
            app.stop()
        elif boundary == "cancel":
            app.cancel_key(source)
        else:
            app.hang_up()
        drain()
        now[0] += 1
        app.talk()
        drain()
        voice._open()
        job[1]("Open Calculator")

    e._listen(SimpleNamespace(get=lambda: e.sound.get_nowait() if not e.sound.empty() else (0, None)),
              SimpleNamespace(idle=False, put=late))
    drain()
    assert not getattr(e, "failed_to_tell", "")
    assert reads == [True] and not desk.did
    now[0] += 2
    pipe(monkeypatch, voice.mic, iter([PACKET, b""]).__next__)
    decode()
    assert desk.did == ["open calculator"]


def test_saturated_queue_is_discarded_before_new_audio(monkeypatch, call):
    app, voice, desk, drain, now, decode, reads = call
    e = voice.ears
    for _ in range(e.sound.maxsize):
        e.feed(bytes(mic.BYTES), now[0])
    assert e.sound.full()
    app.stop()
    drain()
    now[0] += 2
    pipe(monkeypatch, voice.mic, iter([PACKET, b""]).__next__)
    decode()
    assert (desk.did, reads) == (["open calculator"], [True])


def test_stop_clears_unread_decoder_work_and_preserves_shutdown(call):
    app, voice, desk, drain, now, decode, reads = call
    e = voice.ears
    e.jobs.put((PACKET, reads.append), "keep")
    e.jobs.put((PACKET, reads.append))
    app.stop()
    drain()
    assert e.jobs.empty
    e.close()
    e.reset()
    assert e.sound.get_nowait() == (0., None)
    assert not e.jobs.empty and e.jobs.get() is None


@pytest.mark.parametrize("backend", ["pipe", "sounddevice"])
@pytest.mark.parametrize("reset", ["stop", "unmute"])
def test_delivery_waiting_on_talk_lock(monkeypatch, call, backend, reset):
    """Pause delivery after the read, before the voice lock admits the frame."""
    app, voice, desk, drain, now, decode, reads = call
    waiting = threading.Event()
    lock = voice.lock

    class ObservedLock:
        def __enter__(self):
            if threading.current_thread() is worker:
                waiting.set()
            return lock.__enter__()

        def __exit__(self, *exc):
            return lock.__exit__(*exc)

    old, fresh = b"X" * mic.BYTES, b"Y" * mic.BYTES
    frames, errors = [], []
    monkeypatch.setattr(voice.ears, "feed", lambda data, at: frames.append(data))

    @contextlib.contextmanager
    def capture(**options):
        for frame in (old, fresh):
            options["callback"](frame, mic.FRAME, SimpleNamespace(inputBufferAdcTime=0), None)
        yield

    def run():
        try:
            if backend == "pipe":
                pipe(monkeypatch, voice.mic, iter([old, fresh, b""]).__next__)
            else:
                end = SimpleNamespace(is_set=lambda: False, wait=lambda _: True)
                voice.mic._sounddevice(end, "sounddevice", "")
        except Exception as error:
            errors.append(error)

    worker = threading.Thread(target=run, daemon=True)
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(RawInputStream=capture))
    voice._shut_mic()
    voice.lock = ObservedLock()
    voice._open()
    with voice.lock:
        worker.start()
        assert waiting.wait(2)
        if reset == "stop":
            app.stop()
        else:
            app.mute(True)
            app.mute(False)
        drain()
        now[0] += 1
    worker.join(2)
    assert not worker.is_alive() and not errors
    assert len(frames) == 1 and frames[0] == fresh, [f[:1] for f in frames]
    assert [f[:1] for f, at in voice.before] == [b"Y"]
