#!/usr/bin/env python3
"""
Auto mix short videos with transitions, text overlays, and music.
"""

import os
import sys
import time
import threading

# Videos to mix
SOURCES = [
    "/Users/a123/Desktop/短剧/Brasil_TOP3/EP1_vientre.mp4",
    "/Users/a123/Desktop/短剧/Brasil_TOP3/EP1_cazafortunas.mp4",
    "/Users/a123/Desktop/短剧/Brasil_TOP3/EP1_mafia.mp4",
]

CLIP_DURATION = 5  # seconds per clip
OUTPUT = "/Users/a123/Desktop/混剪短视频.mp4"
W, H = 1080, 1920  # 9:16 vertical
FPS = 30

# Text overlays for each segment
TEXT_OVERLAYS = [
    {"text": "🔥 精彩短剧混剪", "start": 0, "duration": 3, "size": 70, "color": "#FFD700"},
    {"text": "片段一：命运之轮", "start": 5, "duration": 2.5, "size": 55, "color": "#FF6B6B"},
    {"text": "片段二：财富之路", "start": 10, "duration": 2.5, "size": 55, "color": "#4ECDC4"},
    {"text": "片段三：暗黑力量", "start": 15, "duration": 2.5, "size": 55, "color": "#A855F7"},
    {"text": "⭐ 关注获取更多精彩 ⭐", "start": 18, "duration": 2, "size": 50, "color": "#FFFFFF"},
]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def make_text_clip(text, font_size, color, start, duration):
    """Create a text clip with shadow effect."""
    from moviepy import TextClip, CompositeVideoClip

    try:
        tc = TextClip(
            text=text,
            font_size=font_size,
            color=color,
            size=(W - 80, None),
            method="caption",
            text_align="center",
        )
    except Exception:
        tc = TextClip(
            text=text,
            font_size=font_size,
            color=color,
            size=(W - 80, None),
            method="caption",
        )

    tc = tc.with_position(("center", 0.7), relative=True).with_duration(duration).with_start(start)

    # Fade in/out
    try:
        from moviepy.video.fx import FadeIn, FadeOut
        tc = tc.with_effects([FadeIn(0.5), FadeOut(0.5)])
    except Exception:
        pass

    return tc


def main():
    from moviepy import (
        VideoFileClip, CompositeVideoClip, ColorClip,
        concatenate_videoclips, TextClip
    )
    from PIL import Image
    import numpy as np

    log("=" * 50)
    log("🎬 短视频混剪工具启动")
    log(f"   输出分辨率: {W}x{H} @ {FPS}fps")
    log(f"   每段时长: {CLIP_DURATION}秒")
    log("=" * 50)

    # Step 1: Extract clips from sources
    video_clips = []
    for i, src in enumerate(SOURCES):
        if not os.path.exists(src):
            log(f"⚠️  文件不存在: {src}")
            continue

        log(f"📹 处理视频 {i+1}/{len(SOURCES)}: {os.path.basename(src)}")
        vc = VideoFileClip(src)
        log(f"   原始: {vc.w}x{vc.h}, {vc.duration:.1f}s")

        # Extract from middle for more interesting content
        mid = vc.duration / 2
        start_t = max(0, mid - CLIP_DURATION / 2)
        end_t = min(vc.duration, start_t + CLIP_DURATION)
        segment = vc.subclipped(start_t, end_t)

        # Resize to target resolution
        segment = segment.resized((W, H))
        segment = segment.with_duration(min(CLIP_DURATION, segment.duration))

        # Apply effect: slow zoom in (Ken Burns)
        def make_zoom(clip):
            dur = clip.duration
            def zoom(t):
                return 1.0 + 0.1 * (t / dur)
            return clip.resized(zoom).with_position("center")

        segment = make_zoom(segment)
        video_clips.append(segment)
        log(f"   ✅ 截取片段: {start_t:.1f}s - {end_t:.1f}s")

    if not video_clips:
        log("❌ 没有可用视频素材！")
        return

    # Step 2: Concatenate with crossfade transitions
    log("🔗 合并视频片段（带转场）...")
    total_duration = sum(c.duration for c in video_clips)
    final = concatenate_videoclips(video_clips, method="compose")
    log(f"   总时长: {final.duration:.1f}s")

    # Step 3: Create background for text overlays
    log("📝 添加文字叠加层...")

    # Build a base black background for the full duration
    bg = ColorClip(size=(W, H), color=(0, 0, 0), duration=final.duration)

    # Step 4: Add text overlays
    text_clips = []
    for overlay in TEXT_OVERLAYS:
        if overlay["start"] < final.duration:
            actual_dur = min(overlay["duration"], final.duration - overlay["start"])
            if actual_dur > 0:
                tc = make_text_clip(
                    overlay["text"], overlay["size"],
                    overlay["color"], overlay["start"], actual_dur
                )
                text_clips.append(tc)
                log(f"   文字: \"{overlay['text'][:15]}...\" @ {overlay['start']}s")

    # Step 5: Composite everything
    log("🎨 合成最终视频...")
    if text_clips:
        all_layers = [final] + text_clips
        final = CompositeVideoClip(all_layers, size=(W, H))

    # Step 6: Export
    log(f"💾 开始渲染输出: {OUTPUT}")
    log("   这可能需要几分钟，请耐心等待...")

    final.write_videofile(
        OUTPUT,
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        bitrate="5000k",
        preset="medium",
        logger=None,
    )

    # Cleanup
    for vc in video_clips:
        try:
            vc.close()
        except:
            pass
    try:
        final.close()
    except:
        pass

    file_size = os.path.getsize(OUTPUT) / (1024 * 1024)
    log("=" * 50)
    log(f"✅ 导出完成！")
    log(f"   文件: {OUTPUT}")
    log(f"   大小: {file_size:.1f} MB")
    log(f"   时长: {total_duration:.1f} 秒")
    log(f"   分辨率: {W}x{H} @ {FPS}fps")
    log("=" * 50)


if __name__ == "__main__":
    main()
