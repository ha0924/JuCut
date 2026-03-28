import asyncio
import logging
from pathlib import Path
from typing import Any

from services.renderer.renderer_interface import IVideoRenderer

logger = logging.getLogger(__name__)


class MoviePyRenderer(IVideoRenderer):
    """MoviePy 2.x 实现，解析 EditScript JSON 驱动剪辑渲染。

    时间字段统一使用毫秒（ms），渲染前除以 1000 转为秒。
    所有 MoviePy API 均使用 2.x 写法（subclipped / with_audio / with_position 等）。
    """

    async def render(
        self,
        source_video_path: str,
        edit_script: dict[str, Any],
        output_path: str,
    ) -> str:
        """异步封装：通过 run_in_executor 避免阻塞事件循环。"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._render_sync,
            source_video_path,
            edit_script,
            output_path,
        )

    def _render_sync(
        self,
        source_video_path: str,
        script: dict[str, Any],
        output_path: str,
    ) -> str:
        """同步渲染主逻辑（CPU 密集型，在线程池中执行）。"""
        from moviepy import (
            VideoFileClip,
            AudioFileClip,
            TextClip,
            CompositeVideoClip,
            CompositeAudioClip,
            concatenate_videoclips,
        )
        from moviepy.video.fx import FadeIn, FadeOut, CrossFadeIn, CrossFadeOut, Resize
        from moviepy.audio.fx import MultiplyVolume, AudioFadeIn, AudioFadeOut, AudioLoop

        cfg = script.get("global", {})
        W, H = cfg.get("resolution", [1080, 1920])
        clips_spec = script.get("clips", [])

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # ① 按 clips 顺序截取、加特效、叠字幕
        processed = []
        for clip_spec in clips_spec:
            clip = self._build_clip(
                clip_spec, source_video_path, W, H,
                VideoFileClip, TextClip, CompositeVideoClip,
                FadeIn, FadeOut, Resize, MultiplyVolume,
            )
            processed.append(clip)

        if not processed:
            logger.warning("No clips to render, using source video directly")
            final = VideoFileClip(source_video_path)
        else:
            # ② 处理片段间转场
            for i, clip_spec in enumerate(clips_spec):
                trans = clip_spec.get("transition", {})
                t_type = trans.get("type", "")
                d = float(trans.get("duration", 0.5))
                if t_type == "crossfade" and i > 0:
                    processed[i - 1] = processed[i - 1].with_effects([CrossFadeOut(d)])
                    processed[i] = processed[i].with_effects([CrossFadeIn(d)])
                elif t_type == "fade" and i > 0:
                    processed[i - 1] = processed[i - 1].with_effects([FadeOut(d)])
                    processed[i] = processed[i].with_effects([FadeIn(d)])

            # ③ 拼接
            final = concatenate_videoclips(processed, method="compose")

        # ④ 背景音乐混合
        bgm_spec = script.get("background_music", {})
        if bgm_spec and bgm_spec.get("src"):
            bgm = self._build_bgm(bgm_spec, final.duration, AudioFileClip, MultiplyVolume, AudioLoop, AudioFadeIn, AudioFadeOut)
            original = final.audio
            if original:
                final = final.with_audio(CompositeAudioClip([original, bgm]))
            else:
                final = final.with_audio(bgm)

        # ⑤ 导出
        final.write_videofile(
            filename=output_path,
            fps=cfg.get("fps", 30),
            codec=cfg.get("codec", "libx264"),
            bitrate=cfg.get("bitrate"),
            audio_codec=cfg.get("audio_codec", "aac"),
            audio_bitrate=cfg.get("audio_bitrate", "192k"),
            preset=cfg.get("preset", "medium"),
            threads=cfg.get("threads", 4),
            pixel_format=cfg.get("pixel_format", "yuv420p"),
            ffmpeg_params=cfg.get("ffmpeg_params", []),
            logger=cfg.get("logger"),
        )

        logger.info("Render completed: %s", output_path)
        return output_path

    def _build_clip(
        self,
        spec: dict,
        source_path: str,
        W: int,
        H: int,
        VideoFileClip,
        TextClip,
        CompositeVideoClip,
        FadeIn,
        FadeOut,
        Resize,
        MultiplyVolume,
    ):
        """根据单条 clip_spec 构建 VideoClip（含字幕叠加）。"""
        src = spec.get("src") or source_path
        t_start = spec.get("t_start_ms", 0) / 1000.0
        t_end = spec.get("t_end_ms") and spec["t_end_ms"] / 1000.0

        clip = VideoFileClip(src).subclipped(t_start, t_end)

        # 调整分辨率
        clip = clip.with_effects([Resize((W, H))])

        # 音量
        vol = float(spec.get("volume", 1.0))
        if vol != 1.0:
            clip = clip.with_effects([MultiplyVolume(vol)])

        # 片段特效（FadeIn / FadeOut）
        effects_list = []
        for fx in spec.get("effects", []):
            fx_type = fx.get("type", "")
            dur = float(fx.get("duration", 0.5))
            if fx_type == "FadeIn":
                effects_list.append(FadeIn(dur))
            elif fx_type == "FadeOut":
                effects_list.append(FadeOut(dur))
        if effects_list:
            clip = clip.with_effects(effects_list)

        # 字幕叠加
        subtitle_clips = []
        for sub in spec.get("subtitles", []):
            txt_clip = self._build_text_clip(sub, TextClip)
            if txt_clip:
                subtitle_clips.append(txt_clip)

        if subtitle_clips:
            clip = CompositeVideoClip([clip, *subtitle_clips])

        return clip

    def _build_text_clip(self, sub: dict, TextClip):
        """构建单条字幕 TextClip。"""
        text = sub.get("text", "").strip()
        if not text:
            return None

        t_start = sub.get("t_start_ms", 0) / 1000.0
        t_end = sub.get("t_end_ms") and sub["t_end_ms"] / 1000.0
        duration = (t_end - t_start) if t_end else None

        pos = sub.get("position", ["center", 0.85])
        relative = sub.get("position_relative", True)

        txt_clip = TextClip(
            text=text,
            font=sub.get("font", "assets/fonts/NotoSansSC-Bold.ttf"),
            font_size=sub.get("font_size", 48),
            color=sub.get("color", "white"),
            bg_color=sub.get("bg_color"),
            stroke_color=sub.get("stroke_color", "black"),
            stroke_width=sub.get("stroke_width", 2),
            text_align=sub.get("text_align", "center"),
            method=sub.get("method", "caption"),
            size=sub.get("size", [900, None]),
        )

        if duration:
            txt_clip = txt_clip.with_duration(duration)

        txt_clip = txt_clip.with_start(t_start).with_position(pos, relative=relative)
        return txt_clip

    def _build_bgm(
        self,
        spec: dict,
        video_duration: float,
        AudioFileClip,
        MultiplyVolume,
        AudioLoop,
        AudioFadeIn,
        AudioFadeOut,
    ):
        """构建背景音乐 AudioClip。"""
        bgm = AudioFileClip(spec["src"])

        if spec.get("loop"):
            bgm = bgm.with_effects([AudioLoop(duration=video_duration)])

        vol = float(spec.get("volume", 0.3))
        bgm = bgm.with_effects([MultiplyVolume(vol)])

        for fx in spec.get("effects", []):
            fx_type = fx.get("type", "")
            dur = float(fx.get("duration", 2.0))
            if fx_type == "AudioFadeIn":
                bgm = bgm.with_effects([AudioFadeIn(dur)])
            elif fx_type == "AudioFadeOut":
                bgm = bgm.with_effects([AudioFadeOut(dur)])

        return bgm
