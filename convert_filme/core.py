import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ConversionJob:
    source: Path
    destination: Path


class ConversionError(Exception):
    """Erro reportavel ocorrido durante uma conversao."""


def simplify_name(filename):
    name = Path(filename).stem
    name = re.sub(r"\[.*?\]", "", name)

    episode = re.search(r"(S\d{2}E\d{2})", name, re.IGNORECASE)
    if episode:
        title = re.sub(r"[._\-]+", " ", name[:episode.start()])
        title = "_".join(title.split())
        return f"{title}_{episode.group(1).upper()}"

    name = re.sub(
        r"(WEB.?DL|WEBRip|BluRay|REMUX|HDRip|x264|x265|HEVC|DUAL|AAC|DDP.*|1080p|720p|2160p).*",
        "",
        name,
        flags=re.IGNORECASE,
    )
    name = re.sub(r"[._\-]+", " ", name)
    name = "_".join(name.split())
    return name or Path(filename).stem or "video"


def _is_within(path, parent):
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def find_conversion_jobs(source_directory, destination_directory):
    source = Path(source_directory).expanduser().resolve()
    destination = Path(destination_directory).expanduser().resolve()

    if not source.is_dir():
        raise FileNotFoundError(f"A pasta de origem nao existe: {source}")
    if source == destination or _is_within(source, destination):
        raise ValueError(
            "A pasta de destino nao pode ser a origem nem uma pasta que contenha a origem."
        )

    files = []

    def raise_walk_error(error):
        raise error

    for current_directory, directories, filenames in os.walk(
        source, onerror=raise_walk_error
    ):
        current = Path(current_directory).resolve()
        directories[:] = [
            directory
            for directory in directories
            if not _is_within((current / directory).resolve(), destination)
        ]
        for filename in filenames:
            file_path = current / filename
            if file_path.suffix.casefold() == ".mkv":
                files.append(file_path)

    files.sort(key=lambda path: str(path.relative_to(source)).casefold())
    reserved_destinations = set()
    jobs = []

    for file_path in files:
        base_name = simplify_name(file_path.name)
        candidate = destination / f"{base_name}.mp4"
        suffix = 2
        while str(candidate).casefold() in reserved_destinations:
            candidate = destination / f"{base_name}__{suffix}.mp4"
            suffix += 1
        reserved_destinations.add(str(candidate).casefold())
        jobs.append(ConversionJob(file_path, candidate))

    return jobs


def _hidden_process_options():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def get_duration_seconds(source):
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(source),
    ]
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            **_hidden_process_options(),
        )
        return float(result.stdout.strip())
    except FileNotFoundError:
        return None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def convert_file(job, progress_callback, log_callback):
    duration = get_duration_seconds(job.source)
    if duration is None:
        log_callback("Duracao indisponivel; o progresso individual nao sera estimado.")

    command = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-v",
        "error",
        "-progress",
        "pipe:1",
        "-i",
        str(job.source),
        "-c:v",
        "copy",
        "-c:a",
        "copy",
        "-y",
        str(job.destination),
    ]

    process = None
    recent_errors = []
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            **_hidden_process_options(),
        )

        if process.stdout is None:
            raise ConversionError("Nao foi possivel ler a saida do FFmpeg.")

        for output_line in process.stdout:
            line = output_line.strip()
            if not line:
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                if key in ("out_time_us", "out_time_ms") and duration:
                    try:
                        seconds = int(value) / 1_000_000
                        percent = max(0, min(99, int(seconds * 100 / duration)))
                        progress_callback(percent)
                    except ValueError:
                        pass
                elif key == "progress" and value == "end":
                    progress_callback(100)
                elif key not in (
                    "frame",
                    "fps",
                    "stream_0_0_q",
                    "bitrate",
                    "total_size",
                    "out_time",
                    "dup_frames",
                    "drop_frames",
                    "speed",
                    "progress",
                    "out_time_us",
                    "out_time_ms",
                ):
                    log_callback(line)
                continue

            recent_errors.append(line)
            del recent_errors[:-8]
            log_callback(line)

        return_code = process.wait()
        if return_code != 0:
            details = "\n".join(recent_errors)
            message = f"FFmpeg terminou com codigo {return_code}."
            if details:
                message = f"{message}\n{details}"
            raise ConversionError(message)
        progress_callback(100)
    except (OSError, subprocess.SubprocessError):
        if process is not None and process.poll() is None:
            process.wait()
        raise
    except ConversionError:
        raise
