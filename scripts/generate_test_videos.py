"""Generate deterministic MP4 test fixtures and synthetic warehouse demo + ground-truth CSV."""

from __future__ import annotations

import csv
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
import ultralytics


def _make_warehouse_bg(width: int = 640, height: int = 480) -> np.ndarray:
    """Create a static warehouse-like background with floor perspective & storage racks."""
    bg = np.full((height, width, 3), (46, 52, 64), dtype=np.uint8)
    # Wall / ceiling band
    cv2.rectangle(bg, (0, 0), (width, 150), (62, 70, 86), -1)
    # Floor area
    cv2.rectangle(bg, (0, 150), (width, height), (78, 84, 92), -1)
    # Storage rack silhouettes on left and right
    for x0 in (20, 500):
        cv2.rectangle(bg, (x0, 40), (x0 + 110, 175), (42, 48, 58), 2)
        for y_shelf in (85, 130):
            cv2.line(bg, (x0, y_shelf), (x0 + 110, y_shelf), (52, 58, 70), 2)
    # Floor lane markings
    cv2.line(bg, (0, 320), (width, 320), (140, 145, 120), 2)
    cv2.line(bg, (0, 430), (width, 430), (140, 145, 120), 2)
    return bg


def _encode_frames_h264(frames: list[np.ndarray], out_path: Path, fps: float) -> None:
    """Encode BGR frames to browser-compatible H.264 yuv420p MP4 via ffmpeg."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is required on PATH to generate H.264 test videos.")
    h, w = frames[0].shape[:2]
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{w}x{h}",
        "-r",
        f"{fps}",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-loglevel",
        "error",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    for f in frames:
        proc.stdin.write(f.tobytes())
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg encode failed ({ret}): {stderr}")


def _paste_patch(canvas: np.ndarray, patch: np.ndarray, x: int, y: int) -> None:
    ch, cw = canvas.shape[:2]
    ph, pw = patch.shape[:2]
    x1 = max(0, x)
    y1 = max(0, y)
    x2 = min(cw, x + pw)
    y2 = min(ch, y + ph)
    if x2 <= x1 or y2 <= y1:
        return
    px1 = x1 - x
    py1 = y1 - y
    px2 = px1 + (x2 - x1)
    py2 = py1 + (y2 - y1)
    canvas[y1:y2, x1:x2] = patch[py1:py2, px1:px2]


def generate_empty_scene(out_path: Path, duration_sec: int = 5, fps: int = 15) -> None:
    bg = _make_warehouse_bg()
    frames = [bg.copy() for _ in range(duration_sec * fps)]
    _encode_frames_h264(frames, out_path, fps=fps)


def generate_corrupted_file(out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(b"NOT_AN_MP4_CONTAINER_CORRUPTED_BYTES_" * 32)


def generate_vfr_video(out_path: Path) -> None:
    """Create a genuine VFR MP4 where consecutive frame durations vary (40ms to 280ms)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bg = _make_warehouse_bg(320, 240)
    durations = [
        0.04, 0.24, 0.05, 0.28, 0.04, 0.16, 0.08, 0.22, 0.05, 0.25,
        0.04, 0.20, 0.06, 0.26, 0.05, 0.18, 0.04, 0.24, 0.08, 0.16,
    ]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        concat_lines = ["ffconcat version 1.0"]
        for i, dur in enumerate(durations):
            img = bg.copy()
            cv2.putText(
                img,
                f"frame {i}",
                (20, 120),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (230, 230, 230),
                2,
            )
            img_path = tmp_dir / f"f_{i:03d}.png"
            cv2.imwrite(str(img_path), img)
            concat_lines.append(f"file '{img_path.as_posix()}'")
            concat_lines.append(f"duration {dur:.3f}")
        concat_lines.append(f"file '{(tmp_dir / f'f_{len(durations)-1:03d}.png').as_posix()}'")
        list_file = tmp_dir / "frames.txt"
        list_file.write_text("\n".join(concat_lines), encoding="utf-8")

        cmd = [
            "ffmpeg",
            "-y",
            "-safe",
            "0",
            "-f",
            "concat",
            "-i",
            str(list_file),
            "-fps_mode",
            "vfr",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-loglevel",
            "error",
            str(out_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg VFR encode failed: {proc.stderr}")


def generate_synthetic_warehouse_demo(
    out_video: Path,
    out_gt_csv: Path,
    duration_sec: int = 30,
    fps: int = 15,
) -> None:
    """Create a 30s warehouse demo video using real Ultralytics asset crops + GT CSV."""
    assets_dir = Path(ultralytics.__file__).parent / "assets"
    zidane = cv2.imread(str(assets_dir / "zidane.jpg"))
    bus = cv2.imread(str(assets_dir / "bus.jpg"))
    if zidane is None or bus is None:
        raise RuntimeError(f"Cannot load Ultralytics assets from {assets_dir}")

    # Real person and bus patches sized appropriately for 640x480 detection
    person_a = cv2.resize(zidane[30:715, 735:1155], (115, 200))
    person_b = cv2.resize(zidane[160:715, 110:660], (130, 185))
    bus_patch = cv2.resize(bus[200:760, 10:800], (250, 175))

    bg = _make_warehouse_bg(640, 480)
    total_frames = duration_sec * fps
    frames: list[np.ndarray] = []

    # Ground-truth passages (video_id, class, object_instance, start_ms, end_ms)
    passages = [
        ("synthetic_warehouse_demo", "person", "person_solo_1", 2000, 9000),
        ("synthetic_warehouse_demo", "bus", "bus_pass_1", 4000, 8500),
        ("synthetic_warehouse_demo", "person", "person_cross_left", 11000, 18000),
        ("synthetic_warehouse_demo", "person", "person_cross_right", 11000, 18000),
        ("synthetic_warehouse_demo", "bus", "bus_pass_2", 20000, 26000),
    ]

    for idx in range(total_frames):
        t_ms = int(round((idx / fps) * 1000.0))
        canvas = bg.copy()

        # 1. person_solo_1: 2000..9000 ms, walks left -> right in foreground
        if 2000 <= t_ms <= 9000:
            prog = (t_ms - 2000) / 7000.0
            x = int(-40 + prog * 580)
            _paste_patch(canvas, person_a, x, 240)

        # 2. bus_pass_1: 4000..8500 ms, drives right -> left in upper lane
        if 4000 <= t_ms <= 8500:
            prog = (t_ms - 4000) / 4500.0
            x = int(580 - prog * 740)
            _paste_patch(canvas, bus_patch, x, 110)

        # 3. Crossing people: 11000..18000 ms
        if 11000 <= t_ms <= 18000:
            prog = (t_ms - 11000) / 7000.0
            x_left = int(10 + prog * 510)
            x_right = int(510 - prog * 510)
            _paste_patch(canvas, person_a, x_left, 235)
            _paste_patch(canvas, person_b, x_right, 250)

        # 4. bus_pass_2: 20000..26000 ms (separated by >11s gap from pass 1)
        if 20000 <= t_ms <= 26000:
            prog = (t_ms - 20000) / 6000.0
            x = int(-120 + prog * 680)
            _paste_patch(canvas, bus_patch, x, 115)

        frames.append(canvas)

    _encode_frames_h264(frames, out_video, fps=fps)

    out_gt_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_gt_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["video_id", "class", "object_instance", "start_ms", "end_ms"])
        for row in passages:
            writer.writerow(row)


def main() -> None:
    fixtures = Path("tests/fixtures")
    uploads = Path("data/uploads")
    fixtures.mkdir(parents=True, exist_ok=True)
    uploads.mkdir(parents=True, exist_ok=True)

    print("Generating empty_scene.mp4...")
    generate_empty_scene(fixtures / "empty_scene.mp4")

    print("Generating corrupted.mp4...")
    generate_corrupted_file(fixtures / "corrupted.mp4")

    print("Generating vfr_test.mp4...")
    generate_vfr_video(fixtures / "vfr_test.mp4")

    print("Generating synthetic_warehouse_demo.mp4 + ground truth CSV...")
    demo_mp4 = uploads / "synthetic_warehouse_demo.mp4"
    demo_gt = uploads / "synthetic_warehouse_demo_gt.csv"
    generate_synthetic_warehouse_demo(demo_mp4, demo_gt)
    shutil.copy2(demo_mp4, fixtures / "synthetic_warehouse_demo.mp4")
    shutil.copy2(demo_gt, fixtures / "synthetic_warehouse_demo_gt.csv")
    print("All test fixtures generated successfully.")


if __name__ == "__main__":
    main()
