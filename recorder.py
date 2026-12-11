import ctypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from contextlib import ExitStack
from pathlib import Path

from capture_geometry import CaptureRect


def find_ffmpeg():
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    executable_folder = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else root
    for candidate in (root / "ffmpeg.exe", executable_folder / "ffmpeg.exe",
                      root.parent / "ShineScreenRecorder" / "ffmpeg.exe"):
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("ffmpeg")
    if not found:
        raise RuntimeError("FFmpeg indisponível. Instale o FFmpeg, inclua-o no PATH e reabra o aplicativo.")
    return found


def video_command(ffmpeg, source, output, seconds=None):
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "gdigrab", "-framerate", "30", "-draw_mouse", "1"]
    if isinstance(source, CaptureRect):
        cmd += ["-offset_x", str(source.x), "-offset_y", str(source.y),
                "-video_size", f"{source.width}x{source.height}"]
        source = "desktop"
    elif source == "desktop":
        user32 = ctypes.windll.user32
        width, height = (user32.GetSystemMetrics(i) for i in (0, 1))
        cmd += ["-offset_x", "0", "-offset_y", "0", "-video_size", f"{width}x{height}"]
    cmd += ["-i", source]
    if seconds is not None:
        cmd += ["-t", str(seconds)]
    return cmd + ["-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                  "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21",
                  "-pix_fmt", "yuv420p", str(output)]


def export_command(ffmpeg, video, audio, output):
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video)]
    for path in audio:
        cmd += ["-i", str(path)]
    cmd += ["-map", "0:v", "-c:v", "copy"]
    if len(audio) == 2:
        cmd += ["-filter_complex", "[1:a][2:a]amix=inputs=2:duration=longest:normalize=1[mix]",
                "-map", "[mix]", "-metadata:s:a:0", "handler_name=Mixagem"]
    for index, path in enumerate(audio, 1):
        stream = index if len(audio) == 2 else 0
        cmd += ["-map", f"{index}:a", f"-metadata:s:a:{stream}", f"handler_name={path.stem}"]
    if audio:
        for stream in range(3 if len(audio) == 2 else 1):
            cmd += [f"-disposition:a:{stream}", "default" if stream == 0 else "0"]
        cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
    return cmd + ["-movflags", "+faststart", str(output)]


class AudioCapture:
    def __init__(self, stack, inputs, directory):
        import pyaudiowpatch as pa

        self.streams = []
        self.files = []
        self.errors = []
        self.clock = 0.0
        self.tracks = []
        if not inputs:
            return
        audio = pa.PyAudio()
        stack.callback(audio.terminate)
        for name in inputs:
            try:
                device = (audio.get_default_wasapi_loopback() if name == "Sistema"
                          else audio.get_default_wasapi_device(d_out=False))
                path = directory / f"{name}.wav"
                channels = min(2, int(device["maxInputChannels"]))
                rate = int(device["defaultSampleRate"])
                wav = stack.enter_context(wave.open(str(path), "wb"))
                wav.setparams((channels, 2, rate, 0, "NONE", "not compressed"))

                def write(data, frames, timing, status, target=wav, source=name,
                          sample_rate=rate, frame_bytes=channels * 2):
                    try:
                        now = time.monotonic()
                        latency = timing["current_time"] - timing["input_buffer_adc_time"]
                        delay = latency if 0 < latency < 0.25 else frames / sample_rate
                        position = max(0, round((now - self.clock - delay) * sample_rate))
                        gap = position - target.tell()
                        if gap > sample_rate * 0.075:
                            target.writeframesraw(bytes(gap * frame_bytes))
                        target.writeframesraw(data)
                    except Exception as error:
                        self.errors.append(f"{source}: {error}")
                        return None, pa.paAbort
                    if status & pa.paInputOverflow and not self.errors:
                        self.errors.append(f"{source}: houve perda de amostras.")
                    return None, pa.paContinue

                stream = audio.open(format=pa.paInt16, channels=channels, rate=rate,
                                    input=True, input_device_index=device["index"],
                                    frames_per_buffer=1024, stream_callback=write, start=False)
                stack.callback(stream.close)
                self.streams.append(stream)
                self.files.append(path)
                self.tracks.append((wav, rate, channels * 2))
            except (OSError, ValueError, LookupError) as error:
                raise RuntimeError(f"{name} indisponível. Confira o dispositivo padrão e as permissões de áudio do Windows. {error}") from error

    def finish(self, duration):
        for stream in self.streams:
            stream.stop_stream()
        for wav, rate, frame_bytes in self.tracks:
            remaining = max(0, int(duration * rate) - wav.tell())
            while remaining:
                frames = min(remaining, rate)
                wav.writeframesraw(bytes(frames * frame_bytes))
                remaining -= frames


def capture_segment(directory, stop, inputs=(), source="desktop", seconds=None,
                    status=lambda _: None):
    ffmpeg = find_ffmpeg()
    directory.mkdir()
    video = directory / "captura.mkv"
    log = directory / "captura.log"
    try:
        with ExitStack() as stack:
            capture = AudioCapture(stack, inputs, directory)
            with log.open("wb") as logfile:
                command = video_command(ffmpeg, source, video, seconds)
                started = time.monotonic()
                with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                      stderr=logfile, creationflags=subprocess.CREATE_NO_WINDOW) as process:
                    try:
                        capture.clock = time.monotonic()
                        for stream in capture.streams:
                            stream.start_stream()
                        status("Gravando")
                        deadline = started + seconds + 12 if seconds is not None else None
                        while process.poll() is None:
                            if stop.wait(0.05):
                                try:
                                    process.communicate(b"q", timeout=10)
                                except BrokenPipeError:
                                    process.wait(timeout=10)
                                break
                            if deadline is not None and time.monotonic() > deadline:
                                raise RuntimeError("A captura excedeu o tempo de teste.")
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait()
                    if process.returncode:
                        raise RuntimeError(log.read_text(errors="replace").strip() or "A captura de vídeo falhou.")
                capture.finish((seconds if seconds is not None else time.monotonic() - started) + 1)
        return directory, capture.errors
    except Exception:
        if not video.exists() or not video.stat().st_size:
            shutil.rmtree(directory, ignore_errors=True)
        raise


def media_duration(ffmpeg, input_path):
    result = subprocess.run([ffmpeg, "-hide_banner", "-nostdin", "-i", str(input_path)],
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    duration = re.search(rb"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr)
    if duration is None:
        return None
    hours, minutes, seconds = map(float, duration.groups())
    return hours * 3600 + minutes * 60 + seconds


def export_percent(line, duration):
    key, _, value = line.partition("=")
    if key != "out_time_us" or not duration:
        return None
    try:
        return min(99, max(0, int(value) * 100 // round(duration * 1_000_000)))
    except (ValueError, ZeroDivisionError):
        return None


def run_export(command, duration, log, stage, progress):
    args = [command[0], "-nostdin", "-nostats", "-stats_period", "0.1", "-progress", "pipe:1",
            *command[1:]]
    last = 0 if duration else None
    progress(stage, last)
    with log.open("wb") as error_file:
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=error_file, text=True,
                              encoding="utf-8", errors="replace",
                              creationflags=subprocess.CREATE_NO_WINDOW) as process:
            for line in process.stdout:
                percent = export_percent(line.strip(), duration)
                if percent is not None and percent > last:
                    last = percent
                    progress(stage, percent)
            code = process.wait()
    if code:
        raise RuntimeError(log.read_text(encoding="utf-8", errors="replace").strip() or
                           f"O FFmpeg encerrou com código {code}.")
    progress(stage, 100)


def export_session(parts, output, progress=lambda _stage, _value: None):
    if not parts:
        raise RuntimeError("Nenhum trecho foi gravado.")
    if output.exists():
        raise FileExistsError(f"Já existe um arquivo em {output}.")
    directory = parts[0].parent
    ffmpeg = find_ffmpeg()
    exported = []
    for index, part in enumerate(parts, 1):
        video = part / "captura.mkv"
        audio = [path for name in ("Microfone.wav", "Sistema.wav") if (path := part / name).is_file()]
        target = directory / f"parte-{index:04d}.mp4"
        stage = "Exportando vídeo" if len(parts) == 1 else f"Exportando trecho {index}/{len(parts)}"
        progress(stage, None)
        duration = media_duration(ffmpeg, video)
        run_export(export_command(ffmpeg, video, audio, target), duration,
                   part / "exportacao.log", stage, progress)
        exported.append(target)
    return join_segments(exported, output, progress)


def record(output, stop, inputs=(), source="desktop", seconds=None, status=lambda _: None):
    """Capture and export a single segment for standalone recordings."""
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    work = Path(tempfile.mkdtemp(prefix="shine-", dir=output.parent))
    try:
        part, warnings = capture_segment(work / "trecho-0000", stop, inputs, source, seconds, status)
        status("Finalizando vídeo…")
        return export_session([part], output), warnings
    except Exception as error:
        if any(work.iterdir()):
            raise RuntimeError(f"{error}\nArquivos para recuperação: {work}") from error
        work.rmdir()
        raise


def join_segments(parts, output, progress=lambda _stage, _value: None):
    if not parts:
        raise RuntimeError("Nenhum trecho foi gravado.")
    directory = parts[0].parent
    ready = parts[0]
    if len(parts) > 1:
        stage = "Unindo trechos"
        progress(stage, None)
        manifest = directory / "partes.txt"
        manifest.write_text("".join(f"file '{part.name}'\n" for part in parts), encoding="ascii")
        ready = directory / "unido.mp4"
        ffmpeg = find_ffmpeg()
        durations = [media_duration(ffmpeg, part) for part in parts]
        duration = sum(durations) if all(durations) else None
        command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                   "-f", "concat", "-safe", "1", "-i", str(manifest), "-map", "0",
                   "-c", "copy", "-movflags", "+faststart", str(ready)]
        run_export(command, duration, directory / "uniao.log", stage, progress)
    progress("Salvando arquivo", None)
    os.rename(ready, output)
    shutil.rmtree(directory, ignore_errors=True)
    return output
