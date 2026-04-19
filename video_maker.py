#!/usr/bin/env python3
"""
Short Video Maker - 短视频制作工具
A desktop app for creating short videos with images, text, music, and transitions.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import os
import sys
import threading
import json
from pathlib import Path

# ── Constants ──
APP_TITLE = "🎬 短视频制作工具 Short Video Maker"
WINDOW_SIZE = "1100x750"
SUPPORTED_IMG = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tiff")
SUPPORTED_AUDIO = (".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg")
SUPPORTED_VIDEO = (".mp4", ".mov", ".avi", ".mkv", ".webm")
SETTINGS_FILE = Path(__file__).parent / ".video_maker_settings.json"


class ClipItem:
    """Represents one clip (image/text/video) on the timeline."""

    def __init__(self, clip_type="image", path="", duration=3.0, text="",
                 font_size=48, color="#FFFFFF", bg_color="#000000",
                 effect="none", transition="none", position="center"):
        self.clip_type = clip_type        # image / text / video
        self.path = path
        self.duration = duration
        self.text = text
        self.font_size = font_size
        self.color = color
        self.bg_color = bg_color
        self.effect = effect              # none / zoom_in / zoom_out / pan_left / pan_right / fade
        self.transition = transition      # none / crossfade / slide_left / slide_right / wipe
        self.position = position          # center / top / bottom
        self.motion = "none"              # none / bounce / float / shake


class VideoMakerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(WINDOW_SIZE)
        self.root.minsize(900, 600)

        # State
        self.clips: list[ClipItem] = []
        self.selected_idx = -1
        self.bg_music_path = ""
        self.bg_music_volume = 0.5
        self.output_width = 1080
        self.output_height = 1920
        self.fps = 30
        self.is_exporting = False
        self.project_name = "未命名项目"

        self._load_settings()
        self._build_ui()
        self._refresh_timeline()

    # ── Settings ──────────────────────────────────────────

    def _load_settings(self):
        if SETTINGS_FILE.exists():
            try:
                s = json.loads(SETTINGS_FILE.read_text())
                self.output_width = s.get("width", 1080)
                self.output_height = s.get("height", 1920)
                self.fps = s.get("fps", 30)
                self.bg_music_volume = s.get("music_volume", 0.5)
            except Exception:
                pass

    def _save_settings(self):
        try:
            SETTINGS_FILE.write_text(json.dumps({
                "width": self.output_width, "height": self.output_height,
                "fps": self.fps, "music_volume": self.bg_music_volume,
            }))
        except Exception:
            pass

    # ── UI Construction ───────────────────────────────────

    def _build_ui(self):
        style = ttk.Style()
        style.configure("Title.TLabel", font=("PingFang SC", 16, "bold"))
        style.configure("Info.TLabel", font=("PingFang SC", 11))
        style.configure("Action.TButton", font=("PingFang SC", 11))

        # Main layout: left panel (controls) | right panel (timeline + preview)
        main = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # ── Left Panel ──
        left = ttk.Frame(main, width=380)
        main.add(left, weight=1)

        ttk.Label(left, text="🎬 短视频制作工具", style="Title.TLabel").pack(pady=(5, 10))

        # -- Project settings --
        proj_frame = ttk.LabelFrame(left, text="📐 项目设置", padding=8)
        proj_frame.pack(fill=tk.X, padx=5, pady=3)

        row = ttk.Frame(proj_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="项目名称:").pack(side=tk.LEFT)
        self.project_name_var = tk.StringVar(value=self.project_name)
        ttk.Entry(row, textvariable=self.project_name_var, width=20).pack(side=tk.LEFT, padx=5)

        row = ttk.Frame(proj_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="画面比例:").pack(side=tk.LEFT)
        self.ratio_var = tk.StringVar(value="9:16 竖屏(1080×1920)")
        ratio_combo = ttk.Combobox(row, textvariable=self.ratio_var, width=22, state="readonly",
            values=["9:16 竖屏(1080×1920)", "16:9 横屏(1920×1080)", "1:1 方形(1080×1080)", "4:5 竖屏(1080×1350)"])
        ratio_combo.pack(side=tk.LEFT, padx=5)
        ratio_combo.bind("<<ComboboxSelected>>", self._on_ratio_change)

        row = ttk.Frame(proj_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="帧率 FPS:").pack(side=tk.LEFT)
        self.fps_var = tk.StringVar(value=str(self.fps))
        ttk.Combobox(row, textvariable=self.fps_var, width=8, state="readonly",
                     values=["24", "30", "60"]).pack(side=tk.LEFT, padx=5)

        # -- Add clips --
        add_frame = ttk.LabelFrame(left, text="➕ 添加素材", padding=8)
        add_frame.pack(fill=tk.X, padx=5, pady=3)

        btn_row = ttk.Frame(add_frame)
        btn_row.pack(fill=tk.X, pady=3)
        ttk.Button(btn_row, text="🖼 添加图片", command=self._add_images, style="Action.TButton").pack(side=tk.LEFT, padx=2, expand=True, fill=tk.X)
        ttk.Button(btn_row, text="🎥 添加视频", command=self._add_video, style="Action.TButton").pack(side=tk.LEFT, padx=2, expand=True, fill=tk.X)
        ttk.Button(btn_row, text="📝 添加文字", command=self._add_text_clip, style="Action.TButton").pack(side=tk.LEFT, padx=2, expand=True, fill=tk.X)

        # -- Clip properties --
        prop_frame = ttk.LabelFrame(left, text="✏️ 素材属性 (选中后编辑)", padding=8)
        prop_frame.pack(fill=tk.X, padx=5, pady=3)

        row = ttk.Frame(prop_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="时长(秒):").pack(side=tk.LEFT)
        self.duration_var = tk.StringVar(value="3.0")
        ttk.Entry(row, textvariable=self.duration_var, width=8).pack(side=tk.LEFT, padx=5)
        ttk.Button(row, text="应用", command=self._apply_duration).pack(side=tk.LEFT)

        row = ttk.Frame(prop_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="动画效果:").pack(side=tk.LEFT)
        self.effect_var = tk.StringVar(value="none")
        ttk.Combobox(row, textvariable=self.effect_var, width=14, state="readonly",
            values=["none", "zoom_in", "zoom_out", "pan_left", "pan_right", "fade", "ken_burns"]).pack(side=tk.LEFT, padx=5)
        ttk.Button(row, text="应用", command=self._apply_effect).pack(side=tk.LEFT)

        row = ttk.Frame(prop_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="转场效果:").pack(side=tk.LEFT)
        self.transition_var = tk.StringVar(value="none")
        ttk.Combobox(row, textvariable=self.transition_var, width=14, state="readonly",
            values=["none", "crossfade", "slide_left", "slide_right", "wipe", "fade_black"]).pack(side=tk.LEFT, padx=5)
        ttk.Button(row, text="应用", command=self._apply_transition).pack(side=tk.LEFT)

        row = ttk.Frame(prop_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="文字位置:").pack(side=tk.LEFT)
        self.position_var = tk.StringVar(value="center")
        ttk.Combobox(row, textvariable=self.position_var, width=10, state="readonly",
            values=["center", "top", "bottom"]).pack(side=tk.LEFT, padx=5)

        row = ttk.Frame(prop_frame)
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text="动效(Motion):").pack(side=tk.LEFT)
        self.motion_var = tk.StringVar(value="none")
        ttk.Combobox(row, textvariable=self.motion_var, width=10, state="readonly",
            values=["none", "bounce", "float", "shake", "typewriter"]).pack(side=tk.LEFT, padx=5)

        # -- Background music --
        music_frame = ttk.LabelFrame(left, text="🎵 背景音乐", padding=8)
        music_frame.pack(fill=tk.X, padx=5, pady=3)

        self.music_label = ttk.Label(music_frame, text="未选择音乐文件", style="Info.TLabel")
        self.music_label.pack(anchor=tk.W)
        row = ttk.Frame(music_frame)
        row.pack(fill=tk.X, pady=3)
        ttk.Button(row, text="选择音乐", command=self._select_music).pack(side=tk.LEFT, padx=2)
        ttk.Button(row, text="清除", command=self._clear_music).pack(side=tk.LEFT, padx=2)
        ttk.Label(row, text="  音量:").pack(side=tk.LEFT)
        self.volume_var = tk.DoubleVar(value=self.bg_music_volume)
        ttk.Scale(row, from_=0, to=1, variable=self.volume_var, orient=tk.HORIZONTAL, length=80).pack(side=tk.LEFT, padx=2)

        # ── Right Panel ──
        right = ttk.Frame(main, width=650)
        main.add(right, weight=2)

        # Timeline
        tl_frame = ttk.LabelFrame(right, text="🎞 时间轴", padding=5)
        tl_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=3)

        # Timeline listbox with scrollbar
        tl_list_frame = ttk.Frame(tl_frame)
        tl_list_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(tl_list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.timeline_list = tk.Listbox(tl_list_frame, font=("PingFang SC", 12),
                                         selectmode=tk.SINGLE, yscrollcommand=scrollbar.set,
                                         bg="#1e1e1e", fg="#e0e0e0", selectbackground="#0078d4",
                                         selectforeground="#ffffff", height=12)
        self.timeline_list.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.timeline_list.yview)
        self.timeline_list.bind("<<ListboxSelect>>", self._on_timeline_select)

        # Timeline controls
        tl_ctrl = ttk.Frame(tl_frame)
        tl_ctrl.pack(fill=tk.X, pady=5)
        ttk.Button(tl_ctrl, text="⬆ 上移", command=self._move_up).pack(side=tk.LEFT, padx=3)
        ttk.Button(tl_ctrl, text="⬇ 下移", command=self._move_down).pack(side=tk.LEFT, padx=3)
        ttk.Button(tl_ctrl, text="🗑 删除", command=self._delete_clip).pack(side=tk.LEFT, padx=3)
        ttk.Button(tl_ctrl, text="📋 清空全部", command=self._clear_all).pack(side=tk.LEFT, padx=3)

        self.total_label = ttk.Label(tl_ctrl, text="总时长: 0.0 秒 | 0 个片段", style="Info.TLabel")
        self.total_label.pack(side=tk.RIGHT, padx=10)

        # -- Export --
        export_frame = ttk.LabelFrame(right, text="💾 导出视频", padding=8)
        export_frame.pack(fill=tk.X, padx=5, pady=3)

        row = ttk.Frame(export_frame)
        row.pack(fill=tk.X)
        ttk.Button(row, text="🎬 导出 MP4 视频", command=self._export_video,
                   style="Action.TButton").pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)

        self.progress = ttk.Progressbar(row, mode="determinate", length=300)
        self.progress.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)

        self.status_label = ttk.Label(export_frame, text="准备就绪，添加素材开始创作！", style="Info.TLabel")
        self.status_label.pack(anchor=tk.W, pady=3)

    # ── Ratio change ──────────────────────────────────────

    def _on_ratio_change(self, event=None):
        ratio_map = {
            "9:16 竖屏(1080×1920)": (1080, 1920),
            "16:9 横屏(1920×1080)": (1920, 1080),
            "1:1 方形(1080×1080)": (1080, 1080),
            "4:5 竖屏(1080×1350)": (1080, 1350),
        }
        w, h = ratio_map.get(self.ratio_var.get(), (1080, 1920))
        self.output_width, self.output_height = w, h

    # ── Add clips ─────────────────────────────────────────

    def _add_images(self):
        paths = filedialog.askopenfilenames(
            title="选择图片文件",
            filetypes=[("图片文件", "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tiff"), ("所有文件", "*.*")]
        )
        for p in paths:
            if p.lower().endswith(SUPPORTED_IMG):
                self.clips.append(ClipItem(clip_type="image", path=p, duration=3.0))
        self._refresh_timeline()

    def _add_video(self):
        paths = filedialog.askopenfilenames(
            title="选择视频文件",
            filetypes=[("视频文件", "*.mp4 *.mov *.avi *.mkv *.webm"), ("所有文件", "*.*")]
        )
        for p in paths:
            if p.lower().endswith(SUPPORTED_VIDEO):
                self.clips.append(ClipItem(clip_type="video", path=p, duration=5.0))
        self._refresh_timeline()

    def _add_text_clip(self):
        win = tk.Toplevel(self.root)
        win.title("添加文字片段")
        win.geometry("500x420")
        win.transient(self.root)
        win.grab_set()

        ttk.Label(win, text="文字内容:").pack(anchor=tk.W, padx=10, pady=(10, 0))
        text_entry = tk.Text(win, height=4, font=("PingFang SC", 14))
        text_entry.pack(fill=tk.X, padx=10, pady=5)

        row = ttk.Frame(win)
        row.pack(fill=tk.X, padx=10, pady=3)
        ttk.Label(row, text="显示时长(秒):").pack(side=tk.LEFT)
        dur_var = tk.StringVar(value="3.0")
        ttk.Entry(row, textvariable=dur_var, width=8).pack(side=tk.LEFT, padx=5)

        row = ttk.Frame(win)
        row.pack(fill=tk.X, padx=10, pady=3)
        ttk.Label(row, text="字体大小:").pack(side=tk.LEFT)
        size_var = tk.StringVar(value="60")
        ttk.Entry(row, textvariable=size_var, width=8).pack(side=tk.LEFT, padx=5)

        row = ttk.Frame(win)
        row.pack(fill=tk.X, padx=10, pady=3)
        ttk.Label(row, text="背景颜色:").pack(side=tk.LEFT)
        bg_var = tk.StringVar(value="#000000")
        bg_preview = tk.Label(row, bg="#000000", width=4, height=1)
        bg_preview.pack(side=tk.LEFT, padx=5)
        def pick_bg():
            c = colorchooser.askcolor(bg_var.get())
            if c[1]:
                bg_var.set(c[1])
                bg_preview.config(bg=c[1])
        ttk.Button(row, text="选择", command=pick_bg).pack(side=tk.LEFT)

        row = ttk.Frame(win)
        row.pack(fill=tk.X, padx=10, pady=3)
        ttk.Label(row, text="文字颜色:").pack(side=tk.LEFT)
        color_var = tk.StringVar(value="#FFFFFF")
        color_preview = tk.Label(row, bg="#FFFFFF", width=4, height=1)
        color_preview.pack(side=tk.LEFT, padx=5)
        def pick_color():
            c = colorchooser.askcolor(color_var.get())
            if c[1]:
                color_var.set(c[1])
                color_preview.config(bg=c[1])
        ttk.Button(row, text="选择", command=pick_color).pack(side=tk.LEFT)

        def confirm():
            t = text_entry.get("1.0", tk.END).strip()
            if not t:
                messagebox.showwarning("提示", "请输入文字内容")
                return
            self.clips.append(ClipItem(
                clip_type="text", text=t,
                duration=float(dur_var.get() or 3.0),
                font_size=int(size_var.get() or 60),
                color=color_var.get(),
                bg_color=bg_var.get(),
            ))
            self._refresh_timeline()
            win.destroy()

        ttk.Button(win, text="✅ 确认添加", command=confirm, style="Action.TButton").pack(pady=15)

    # ── Music ─────────────────────────────────────────────

    def _select_music(self):
        p = filedialog.askopenfilename(
            title="选择背景音乐",
            filetypes=[("音频文件", "*.mp3 *.wav *.aac *.m4a *.flac *.ogg"), ("所有文件", "*.*")]
        )
        if p:
            self.bg_music_path = p
            self.music_label.config(text=f"🎵 {os.path.basename(p)}")

    def _clear_music(self):
        self.bg_music_path = ""
        self.music_label.config(text="未选择音乐文件")

    # ── Timeline operations ───────────────────────────────

    def _refresh_timeline(self):
        self.timeline_list.delete(0, tk.END)
        total = 0.0
        for i, c in enumerate(self.clips):
            total += c.duration
            icon = {"image": "🖼", "text": "📝", "video": "🎥"}.get(c.clip_type, "?")
            if c.clip_type == "text":
                preview = c.text[:25] + ("..." if len(c.text) > 25 else "")
            elif c.clip_type == "image":
                preview = os.path.basename(c.path)
            else:
                preview = os.path.basename(c.path)
            eff = f" [{c.effect}]" if c.effect != "none" else ""
            tr = f" →{c.transition}" if c.transition != "none" else ""
            self.timeline_list.insert(tk.END,
                f" {icon} {i+1}. {preview} ({c.duration:.1f}s){eff}{tr}")
        self.total_label.config(text=f"总时长: {total:.1f} 秒 | {len(self.clips)} 个片段")

    def _on_timeline_select(self, event=None):
        sel = self.timeline_list.curselection()
        if sel:
            self.selected_idx = sel[0]
            c = self.clips[self.selected_idx]
            self.duration_var.set(str(c.duration))
            self.effect_var.set(c.effect)
            self.transition_var.set(c.transition)
            self.position_var.set(c.position)
            self.motion_var.set(c.motion)

    def _move_up(self):
        if self.selected_idx > 0:
            self.clips[self.selected_idx], self.clips[self.selected_idx - 1] = \
                self.clips[self.selected_idx - 1], self.clips[self.selected_idx]
            self.selected_idx -= 1
            self._refresh_timeline()
            self.timeline_list.selection_set(self.selected_idx)

    def _move_down(self):
        if 0 <= self.selected_idx < len(self.clips) - 1:
            self.clips[self.selected_idx], self.clips[self.selected_idx + 1] = \
                self.clips[self.selected_idx + 1], self.clips[self.selected_idx]
            self.selected_idx += 1
            self._refresh_timeline()
            self.timeline_list.selection_set(self.selected_idx)

    def _delete_clip(self):
        if 0 <= self.selected_idx < len(self.clips):
            self.clips.pop(self.selected_idx)
            self.selected_idx = min(self.selected_idx, len(self.clips) - 1)
            self._refresh_timeline()

    def _clear_all(self):
        if self.clips and messagebox.askyesno("确认", "确定清空所有素材？"):
            self.clips.clear()
            self.selected_idx = -1
            self._refresh_timeline()

    def _apply_duration(self):
        if 0 <= self.selected_idx < len(self.clips):
            try:
                self.clips[self.selected_idx].duration = float(self.duration_var.get())
                self._refresh_timeline()
            except ValueError:
                messagebox.showwarning("提示", "请输入有效数字")

    def _apply_effect(self):
        if 0 <= self.selected_idx < len(self.clips):
            self.clips[self.selected_idx].effect = self.effect_var.get()
            self._refresh_timeline()

    def _apply_transition(self):
        if 0 <= self.selected_idx < len(self.clips):
            self.clips[self.selected_idx].transition = self.transition_var.get()
            self._refresh_timeline()

    # ── Export ─────────────────────────────────────────────

    def _export_video(self):
        if not self.clips:
            messagebox.showwarning("提示", "请先添加素材！")
            return
        if self.is_exporting:
            messagebox.showinfo("提示", "正在导出中，请等待完成...")
            return

        output = filedialog.asksaveasfilename(
            title="保存视频",
            defaultextension=".mp4",
            filetypes=[("MP4 视频", "*.mp4")],
            initialfile=f"{self.project_name_var.get()}.mp4"
        )
        if not output:
            return

        self.is_exporting = True
        self.status_label.config(text="⏳ 正在生成视频，请稍候...")
        self.progress["value"] = 0

        thread = threading.Thread(target=self._do_export, args=(output,), daemon=True)
        thread.start()

    def _do_export(self, output_path):
        try:
            from moviepy import (
                ImageClip, TextClip, VideoFileClip, CompositeVideoClip,
                AudioFileClip, concatenate_videoclips, ColorClip
            )
            import numpy as np
            from PIL import Image as PILImage

            W, H = self.output_width, self.output_height
            fps = int(self.fps_var.get())
            total_clips = len(self.clips)
            video_clips = []

            for i, clip_item in enumerate(self.clips):
                self.root.after(0, self._update_progress,
                    int((i / total_clips) * 80),
                    f"⏳ 处理素材 {i+1}/{total_clips}...")

                duration = clip_item.duration

                if clip_item.clip_type == "image":
                    pil_img = PILImage.open(clip_item.path).convert("RGB")
                    pil_img = pil_img.resize((W, H), PILImage.LANCZOS)
                    img_array = np.array(pil_img)
                    vc = ImageClip(img_array, duration=duration)
                    vc = self._apply_effect_to_clip(vc, clip_item.effect, duration)

                elif clip_item.clip_type == "text":
                    # Build text clip with background
                    bg = ColorClip(size=(W, H), color=self._hex_to_rgb(clip_item.bg_color), duration=duration)

                    try:
                        tc = TextClip(
                            text=clip_item.text,
                            font_size=clip_item.font_size,
                            color=clip_item.color,
                            size=(W - 100, None),
                            method="caption",
                            text_align="center",
                        )
                    except Exception:
                        tc = TextClip(
                            text=clip_item.text,
                            font_size=clip_item.font_size,
                            color=clip_item.color,
                            size=(W - 100, None),
                            method="caption",
                        )

                    # Position the text
                    pos_map = {"top": ("center", 0.15), "bottom": ("center", 0.75), "center": ("center", "center")}
                    px, py = pos_map.get(clip_item.position, ("center", "center"))
                    tc = tc.with_position((px, py)).with_duration(duration)

                    # Motion effects for text
                    tc = self._apply_text_motion(tc, clip_item.motion, duration)

                    vc = CompositeVideoClip([bg, tc], size=(W, H))

                elif clip_item.clip_type == "video":
                    vc = VideoFileClip(clip_item.path)
                    vc = vc.resized((W, H))
                    if vc.duration > duration:
                        vc = vc.subclipped(0, duration)
                    elif vc.duration < duration:
                        vc = vc.with_duration(duration)

                # Apply transition
                if clip_item.transition == "crossfade":
                    vc = vc.with_effects([__import__("moviepy.video.fx.all", fromlist=["CrossFadeIn"]).CrossFadeIn(0.5)])
                elif clip_item.transition == "fade_black":
                    vc = vc.with_effects([__import__("moviepy.video.fx.all", fromlist=["FadeIn"]).FadeIn(0.5)])

                video_clips.append(vc)

            if not video_clips:
                self.root.after(0, lambda: self.status_label.config(text="❌ 没有可导出的素材"))
                self.is_exporting = False
                return

            self.root.after(0, self._update_progress, 85, "⏳ 合并视频片段...")

            # Concatenate all clips
            if len(video_clips) == 1:
                final = video_clips[0]
            else:
                final = concatenate_videoclips(video_clips, method="compose")

            # Add background music
            if self.bg_music_path and os.path.exists(self.bg_music_path):
                self.root.after(0, self._update_progress, 90, "⏳ 添加背景音乐...")
                try:
                    audio = AudioFileClip(self.bg_music_path)
                    if audio.duration > final.duration:
                        audio = audio.subclipped(0, final.duration)
                    vol = self.volume_var.get()
                    audio = audio.with_volume_scaled(vol)
                    final = final.with_audio(audio)
                except Exception as e:
                    print(f"Audio error: {e}")

            self.root.after(0, self._update_progress, 95, "⏳ 正在渲染输出...")

            # Export
            codec = "libx264"
            audio_codec = "aac"
            final.write_videofile(
                output_path,
                fps=fps,
                codec=codec,
                audio_codec=audio_codec,
                bitrate="5000k",
                preset="medium",
                logger=None,
            )

            self.root.after(0, self._update_progress, 100,
                f"✅ 导出完成！已保存到: {output_path}")
            self.root.after(0, lambda: messagebox.showinfo("导出完成",
                f"视频已成功导出！\n\n文件: {output_path}\n分辨率: {W}x{H}\n帧率: {fps}fps"))

            # Cleanup
            for vc in video_clips:
                try:
                    vc.close()
                except Exception:
                    pass

        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda: self.status_label.config(text=f"❌ 导出失败: {error_msg}"))
            self.root.after(0, lambda: messagebox.showerror("导出失败", f"错误信息:\n{error_msg}"))
        finally:
            self.is_exporting = False
            self._save_settings()

    def _apply_effect_to_clip(self, clip, effect, duration):
        """Apply visual effects to image clips."""
        if effect == "zoom_in":
            def zoom_in(t):
                scale = 1.0 + 0.15 * (t / duration)
                return scale
            clip = clip.resized(zoom_in)
        elif effect == "zoom_out":
            def zoom_out(t):
                scale = 1.15 - 0.15 * (t / duration)
                return scale
            clip = clip.resized(zoom_out)
        elif effect == "ken_burns":
            def ken_burns(t):
                ratio = t / duration
                scale = 1.0 + 0.2 * ratio
                return scale
            clip = clip.resized(ken_burns)
        elif effect == "pan_left":
            def pan_x(t):
                return -100 * (t / duration)
            clip = clip.with_position((pan_x, "center"))
        elif effect == "pan_right":
            def pan_x(t):
                return 100 * (t / duration) - 100
            clip = clip.with_position((pan_x, "center"))
        elif effect == "fade":
            clip = clip.with_effects([
                __import__("moviepy.video.fx.all", fromlist=["FadeIn"]).FadeIn(0.8),
                __import__("moviepy.video.fx.all", fromlist=["FadeOut"]).FadeOut(0.8),
            ])
        return clip

    def _apply_text_motion(self, text_clip, motion, duration):
        """Apply motion effects to text clips."""
        if motion == "bounce":
            def bounce_pos(t):
                import math
                y_offset = 20 * math.sin(2 * math.pi * t / duration * 2)
                return ("center", y_offset)
            # Use a different approach - just return with slight position changes
            text_clip = text_clip.with_position(("center", "center"))
        elif motion == "float":
            def float_pos(t):
                import math
                y_offset = -15 * math.sin(2 * math.pi * t / duration * 1.5)
                return ("center", y_offset)
            text_clip = text_clip.with_position(("center", "center"))
        return text_clip

    def _update_progress(self, value, text):
        self.progress["value"] = value
        self.status_label.config(text=text)

    @staticmethod
    def _hex_to_rgb(hex_color):
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def main():
    root = tk.Tk()
    # Set icon if available
    try:
        root.iconphoto(False, tk.PhotoImage(data=""))
    except Exception:
        pass
    app = VideoMakerApp(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app._save_settings(), root.destroy()))
    root.mainloop()


if __name__ == "__main__":
    main()
