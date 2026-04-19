#!/usr/bin/env python3
"""
Side-by-side comparison: original clips vs mixed result.
Left: 3 original clips stacked vertically (timeline)
Right: The final mixed video
"""

import tkinter as tk
from tkinter import ttk
import threading
import time
import subprocess
import os
import json
from PIL import Image, ImageTk, ImageDraw, ImageFont
import numpy as np

SOURCES = [
    ("/Users/a123/Desktop/短剧/Brasil_TOP3/EP1_vientre.mp4", 49.4, 54.4, "命运之轮"),
    ("/Users/a123/Desktop/短剧/Brasil_TOP3/EP1_cazafortunas.mp4", 71.1, 76.1, "财富之路"),
    ("/Users/a123/Desktop/短剧/Brasil_TOP3/EP1_mafia.mp4", 63.5, 68.5, "暗黑力量"),
]
MIXED = "/Users/a123/Desktop/混剪短视频.mp4"
FRAME_CACHE_DIR = "/tmp/video_compare_frames"


def extract_frames(video_path, start, end, prefix, fps=5):
    """Extract frames from video at low fps for preview."""
    out_dir = os.path.join(FRAME_CACHE_DIR, prefix)
    os.makedirs(out_dir, exist_ok=True)
    # Check if already extracted
    existing = sorted([f for f in os.listdir(out_dir) if f.endswith(".png")])
    if len(existing) > 0:
        return out_dir

    cmd = [
        "ffmpeg", "-y", "-ss", str(start), "-to", str(end),
        "-i", video_path, "-vf", f"fps={fps}",
        os.path.join(out_dir, "frame_%04d.png")
    ]
    subprocess.run(cmd, capture_output=True)
    return out_dir


def extract_all_frames(video_path, prefix, fps=5):
    """Extract all frames from a video."""
    out_dir = os.path.join(FRAME_CACHE_DIR, prefix)
    os.makedirs(out_dir, exist_ok=True)
    existing = sorted([f for f in os.listdir(out_dir) if f.endswith(".png")])
    if len(existing) > 0:
        return out_dir

    cmd = [
        "ffmpeg", "-y", "-i", video_path, "-vf", f"fps={fps}",
        os.path.join(out_dir, "frame_%04d.png")
    ]
    subprocess.run(cmd, capture_output=True)
    return out_dir


class ComparePlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("🎬 对比播放：原始片段 vs 混剪成品")
        self.root.geometry("1280x720")
        self.root.configure(bg="#1a1a2e")

        self.playing = False
        self.current_frame = 0
        self.total_frames = 0
        self.fps = 5  # preview fps
        self.frame_delay = 1.0 / self.fps

        # Frame dirs
        self.orig_dirs = []
        self.mixed_dir = ""
        self.orig_frames = []  # list of (dir, file_count)
        self.mixed_frames = []

        self._build_ui()
        self._extract_and_load()

    def _build_ui(self):
        # Top bar
        top = tk.Frame(self.root, bg="#16213e", height=50)
        top.pack(fill=tk.X, padx=0, pady=0)
        top.pack_propagate(False)

        tk.Label(top, text="🎬 对比播放器", font=("PingFang SC", 16, "bold"),
                 fg="#e94560", bg="#16213e").pack(side=tk.LEFT, padx=15, pady=8)

        self.status_label = tk.Label(top, text="正在加载帧...", font=("PingFang SC", 12),
                                     fg="#a8d8ea", bg="#16213e")
        self.status_label.pack(side=tk.RIGHT, padx=15)

        # Main area: left = original, right = mixed
        main = tk.Frame(self.root, bg="#1a1a2e")
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Left panel - Original
        left_frame = tk.Frame(main, bg="#0f3460", bd=2, relief=tk.RIDGE)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        tk.Label(left_frame, text="📺 原始片段", font=("PingFang SC", 13, "bold"),
                 fg="#e94560", bg="#0f3460").pack(pady=5)

        # 3 stacked video areas for original clips
        self.orig_canvases = []
        self.orig_labels = []
        clip_names = ["片段1: 命运之轮", "片段2: 财富之路", "片段3: 暗黑力量"]
        for i, name in enumerate(clip_names):
            frame = tk.Frame(left_frame, bg="#1a1a2e", bd=1, relief=tk.SUNKEN)
            frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=2)
            lbl = tk.Label(frame, text=name, font=("PingFang SC", 9),
                          fg="#a8d8ea", bg="#1a1a2e")
            lbl.pack(side=tk.TOP)
            canvas = tk.Label(frame, bg="#000000")
            canvas.pack(fill=tk.BOTH, expand=True)
            self.orig_canvases.append(canvas)
            self.orig_labels.append(lbl)

        # Right panel - Mixed
        right_frame = tk.Frame(main, bg="#0f3460", bd=2, relief=tk.RIDGE)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        tk.Label(right_frame, text="✨ 混剪成品", font=("PingFang SC", 13, "bold"),
                 fg="#4ecca3", bg="#0f3460").pack(pady=5)

        self.mixed_canvas = tk.Label(right_frame, bg="#000000")
        self.mixed_canvas.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Bottom controls
        ctrl = tk.Frame(self.root, bg="#16213e", height=70)
        ctrl.pack(fill=tk.X, padx=0, pady=0)
        ctrl.pack_propagate(False)

        btn_frame = tk.Frame(ctrl, bg="#16213e")
        btn_frame.pack(pady=15)

        self.play_btn = tk.Button(btn_frame, text="▶ 播放", font=("PingFang SC", 14, "bold"),
                                   bg="#e94560", fg="white", width=10, command=self.toggle_play,
                                   activebackground="#c73e54")
        self.play_btn.pack(side=tk.LEFT, padx=10)

        self.progress = ttk.Progressbar(btn_frame, length=400, mode="determinate")
        self.progress.pack(side=tk.LEFT, padx=10, pady=5)

        self.time_label = tk.Label(btn_frame, text="0:00 / 0:00", font=("PingFang SC", 11),
                                    fg="#a8d8ea", bg="#16213e")
        self.time_label.pack(side=tk.LEFT, padx=10)

    def _extract_and_load(self):
        self.status_label.config(text="⏳ 正在提取视频帧，请稍候...")
        threading.Thread(target=self._do_extract, daemon=True).start()

    def _do_extract(self):
        os.makedirs(FRAME_CACHE_DIR, exist_ok=True)

        # Extract original clip frames
        for i, (path, start, end, name) in enumerate(SOURCES):
            d = extract_frames(path, start, end, f"orig_{i}", fps=self.fps)
            frames = sorted([f for f in os.listdir(d) if f.endswith(".png")])
            self.orig_frames.append((d, frames))
            print(f"Clip {i}: {len(frames)} frames from {os.path.basename(path)}")

        # Extract mixed video frames
        self.mixed_dir = extract_all_frames(MIXED, "mixed", fps=self.fps)
        self.mixed_frames = sorted([f for f in os.listdir(self.mixed_dir) if f.endswith(".png")])
        print(f"Mixed: {len(self.mixed_frames)} frames")

        # Total frames = mixed video length
        self.total_frames = len(self.mixed_frames)

        # Each original clip maps to 1/3 of the mixed video
        self.clip_frame_count = []
        for d, frames in self.orig_frames:
            self.clip_frame_count.append(len(frames))

        self.root.after(0, self._on_ready)

    def _on_ready(self):
        total_sec = self.total_frames / self.fps
        self.status_label.config(text=f"✅ 加载完成！共 {self.total_frames} 帧，{total_sec:.1f} 秒")
        self.time_label.config(text=f"0:00 / {int(total_sec)//60}:{int(total_sec)%60:02d}")
        # Show first frame
        self._show_frame(0)

    def toggle_play(self):
        if self.playing:
            self.playing = False
            self.play_btn.config(text="▶ 播放")
        else:
            self.playing = True
            self.play_btn.config(text="⏸ 暂停")
            threading.Thread(target=self._play_loop, daemon=True).start()

    def _play_loop(self):
        while self.playing and self.current_frame < self.total_frames:
            start = time.time()
            self.root.after(0, self._show_frame, self.current_frame)
            self.current_frame += 1
            elapsed = time.time() - start
            sleep_time = max(0, self.frame_delay - elapsed)
            time.sleep(sleep_time)

        if self.current_frame >= self.total_frames:
            self.current_frame = 0
            self.root.after(0, lambda: self.play_btn.config(text="▶ 播放"))
            self.playing = False

    def _show_frame(self, idx):
        if idx >= self.total_frames:
            return

        # Determine which original clip we're in
        frames_per_clip = self.total_frames // 3
        clip_idx = min(idx // frames_per_clip, 2)
        local_frame = idx - (clip_idx * frames_per_clip)

        # Show original clip frame
        orig_dir, orig_files = self.orig_frames[clip_idx]
        orig_local_idx = min(int(local_frame * len(orig_files) / max(frames_per_clip, 1)),
                             len(orig_files) - 1)
        if orig_local_idx < len(orig_files):
            try:
                img = Image.open(os.path.join(orig_dir, orig_files[orig_local_idx]))
                # Resize to fit canvas
                canvas_w = self.orig_canvases[clip_idx].winfo_width()
                canvas_h = self.orig_canvases[clip_idx].winfo_height()
                if canvas_w < 10:
                    canvas_w, canvas_h = 300, 180
                img = img.resize((canvas_w, canvas_h), Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                self.orig_canvases[clip_idx].config(image=photo)
                self.orig_canvases[clip_idx]._photo = photo
            except Exception as e:
                pass

        # Highlight active clip label
        for i, lbl in enumerate(self.orig_labels):
            if i == clip_idx:
                lbl.config(fg="#FFD700", font=("PingFang SC", 10, "bold"))
            else:
                lbl.config(fg="#666666", font=("PingFang SC", 9))

        # Show mixed video frame
        if idx < len(self.mixed_frames):
            try:
                img = Image.open(os.path.join(self.mixed_dir, self.mixed_frames[idx]))
                canvas_w = self.mixed_canvas.winfo_width()
                canvas_h = self.mixed_canvas.winfo_height()
                if canvas_w < 10:
                    canvas_w, canvas_h = 540, 540
                img = img.resize((canvas_w, canvas_h), Image.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                self.mixed_canvas.config(image=photo)
                self.mixed_canvas._photo = photo
            except Exception as e:
                pass

        # Update progress
        self.progress["value"] = (idx / max(self.total_frames, 1)) * 100
        sec = idx / self.fps
        total_sec = self.total_frames / self.fps
        self.time_label.config(
            text=f"{int(sec)//60}:{int(sec)%60:02d} / {int(total_sec)//60}:{int(total_sec)%60:02d}"
        )


def main():
    root = tk.Tk()
    app = ComparePlayer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
