"""Font atlas renderer using wx fonts – GLUT‑free, DPI‑aware, cross‑platform."""

import unicodedata

import numpy as np
import wx
from OpenGL import GL

# Extra characters the Greek localisation needs beyond ASCII. Only real
# letters are taken from the Greek block: the raw 0x0370-0x0400 range also
# holds standalone accents (tonos / numeral signs, which look like
# apostrophes), modifier marks, and unassigned codepoints. Pango on Linux
# draws those marks with ink outside their reported text extent, so they
# bled into neighbouring glyphs' atlas cells and stamped stray '-like marks
# onto unrelated text — and their zero measured widths could force the whole
# atlas onto a blurry fallback font. The middle dot and en dash are the two
# non-ASCII punctuation characters the translations actually use.
_GREEK_UI_CHARS = (
    "".join(
        chr(i)
        for i in range(0x0370, 0x0400)
        if unicodedata.category(chr(i)) in ("Lu", "Ll")
    )
    + "·–"
)


class FontRenderer:
    """Pre‑renders ASCII and Greek glyphs into an OpenGL texture and draws them."""

    def __init__(self, scale_factor: float = 1.0) -> None:
        """Initialize font renderer with two sizes."""
        self.scale_factor = max(scale_factor, 0.5)
        self._textures = {}
        self._glyphs = {}
        self._atlas_size = {}
        self._build_atlas("small", 12, extra_chars=_GREEK_UI_CHARS)
        self._build_atlas("large", 18, extra_chars=_GREEK_UI_CHARS)
        self._build_atlas("mono", 8, monospace=True)

    def _build_atlas(
        self,
        tag: str,
        logical_size: int,
        monospace: bool = False,
        extra_chars: str = "",
    ) -> None:
        """Build language atlas with fonts chosen for os."""
        chars = [chr(i) for i in range(32, 127)]
        chars += extra_chars
        # deterministic packing order, so any glyph problem is reproducible
        # rather than landing on a random neighbour each build
        chars = sorted(set(chars))
        render_scale = 2
        target_px = int(logical_size * self.scale_factor * render_scale)

        # High‑quality fonts that are widely available.
        if monospace:
            preferred_fonts = [
                "Consolas",  # Windows
                "Menlo",  # macOS
                "DejaVu Sans Mono",  # Linux
                "Liberation Mono",  # RHEL/Fedora
                "Courier New",  # Universal fallback
            ]
        else:
            preferred_fonts = [
                "Segoe UI",  # Windows 10+
                "San Francisco",  # macOS
                "Noto Sans",  # Linux
                "DejaVu Sans",  # Linux fallback
                "Liberation Sans",  # RHEL/Fedora
                "Arial",  # Universal fallback
                "Sans",  # Generic wx fallback
            ]

        font = None
        for family in preferred_fonts:
            font = wx.Font(
                target_px,
                wx.FONTFAMILY_DEFAULT,
                wx.FONTSTYLE_NORMAL,
                wx.FONTWEIGHT_NORMAL,
                False,
                family,
            )
            if font.IsOk():
                break

        if font is None or not font.IsOk():
            font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
            font.SetPixelSize(wx.Size(0, target_px))

        # Measure glyphs, if zero width, try a point‑size fallback.
        bmp = wx.Bitmap(1, 1)
        dc = wx.MemoryDC(bmp)
        dc.SetFont(font)
        widths_px = [dc.GetTextExtent(ch)[0] for ch in chars]
        height_px = dc.GetTextExtent("A")[1] + 4
        dc.SelectObject(wx.NullBitmap)

        if any(w <= 0 for w in widths_px) or height_px <= 4:
            # Fallback to a point‑size font
            font = wx.Font(wx.FontInfo().PointSize(int(logical_size)))  # pyright: ignore[reportAttributeAccessIssue]
            bmp = wx.Bitmap(1, 1)
            dc = wx.MemoryDC(bmp)
            dc.SetFont(font)
            widths_px = [dc.GetTextExtent(ch)[0] for ch in chars]
            height_px = dc.GetTextExtent("A")[1] + 4
            dc.SelectObject(wx.NullBitmap)

        if any(w <= 0 for w in widths_px) or height_px <= 4:
            raise RuntimeError(f"Font atlas {tag}: all glyphs have zero width")

        # each glyph gets a private gutter on both sides: fonts may place ink
        # outside the measured extent (accent overhangs, antialiasing fringe
        # - Pango on Linux especially), and with glyphs packed edge to edge
        # that ink landed inside the neighbouring glyph's texture window
        pad_px = 4

        total_width_px = sum(widths_px) + len(widths_px) * 2 * pad_px
        if total_width_px <= 0:
            raise RuntimeError("Font atlas has zero width")

        # Draw white text on black.
        bitmap = wx.Bitmap(total_width_px, height_px, 24)
        dc = wx.MemoryDC(bitmap)
        dc.SetBackground(wx.BLACK_BRUSH)
        dc.Clear()
        dc.SetFont(font)
        dc.SetTextForeground(wx.WHITE)

        x_px = 0
        glyphs = []
        for i, ch in enumerate(chars):
            w_px = widths_px[i]
            dc.DrawText(ch, x_px + pad_px, 0)
            # the sampled window stays one pixel either side of the measured
            # width (as before), so the quad mapping and advance - and with
            # them all text layout and truncation - are unchanged; overhang
            # ink beyond that lands in the gutter and is simply not sampled
            adv_logical = (w_px + 2) / (self.scale_factor * render_scale)
            glyphs.append(
                {
                    "character": ch,
                    "uv_left": (x_px + pad_px - 1) / total_width_px,
                    "uv_right": (x_px + pad_px + w_px + 1) / total_width_px,
                    "uv_top": 1.0,
                    "uv_bottom": 0.0,
                    "advance": adv_logical,
                }
            )
            x_px += w_px + 2 * pad_px
        dc.SelectObject(wx.NullBitmap)

        # Convert to RGBA using red‑channel intensity as alpha.
        img = bitmap.ConvertToImage()
        w_px = img.GetWidth()
        h_px = img.GetHeight()

        arr_rgb = np.frombuffer(img.GetData(), dtype=np.uint8).reshape((h_px, w_px, 3))

        # Flip image vertically
        arr_rgb_flipped = np.flipud(arr_rgb)

        arr_rgba = np.full((h_px, w_px, 4), 255, dtype=np.uint8)

        # Copy red into alpha
        arr_rgba[:, :, 3] = arr_rgb_flipped[:, :, 0]

        rgba = arr_rgba.tobytes()

        # Upload texture.
        tex_id = GL.glGenTextures(1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, tex_id)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
        GL.glTexImage2D(
            GL.GL_TEXTURE_2D,
            0,
            GL.GL_RGBA,
            w_px,
            h_px,
            0,
            GL.GL_RGBA,
            GL.GL_UNSIGNED_BYTE,
            bytes(rgba),
        )
        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)

        self._textures[tag] = tex_id
        self._glyphs[tag] = {g["character"]: g for g in glyphs}
        self._atlas_size[tag] = (w_px // render_scale, h_px // render_scale)

    def _measure_text_width(self, text: str, size_tag: str) -> float:
        """Return the total logical width of the string using the given atlas."""
        if size_tag not in self._glyphs:
            return 0.0
        glyphs = self._glyphs[size_tag]
        total = 0.0
        for ch in text:
            if ch == "\n":
                continue
            glyph = glyphs.get(ch)
            if glyph:
                total += glyph["advance"]
        return total

    def measure_text_width(self, text: str, size_tag: str) -> float:
        """Return the total logical width of the string using the given atlas."""
        return self._measure_text_width(text, size_tag)

    def truncate_text_to_width(self, text: str, max_width: float, size_tag: str) -> str:
        """Return text shortened to fit within max_width return '...' if needed."""
        if not text:
            return text
        if self._measure_text_width(text, size_tag) <= max_width:
            return text

        ellipsis = "..."
        ellipsis_w = self._measure_text_width(ellipsis, size_tag)
        available = max_width - ellipsis_w
        if available <= 0:
            return ellipsis

        best_len = 0
        for i in range(1, len(text) + 1):
            w = self._measure_text_width(text[:i], size_tag)
            if w <= available:
                best_len = i
            else:
                break
        return text[:best_len] + ellipsis

    def draw_text(
        self, text: str, x: float, y: float, size: str = "small", scale: float = 1.0
    ) -> None:
        """Draw a string at the given world position, optionally scaled."""
        if size not in self._textures:
            return

        GL.glEnable(GL.GL_TEXTURE_2D)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._textures[size])
        GL.glTexEnvi(GL.GL_TEXTURE_ENV, GL.GL_TEXTURE_ENV_MODE, GL.GL_MODULATE)

        glyphs = self._glyphs[size]
        cursor_x = x
        cursor_y = y
        line_h = self._atlas_size[size][1] / self.scale_factor * scale

        for ch in text:
            if ch == "\n":
                cursor_x = x
                cursor_y -= line_h
                continue
            glyph = glyphs.get(ch)
            if glyph is None:
                continue
            adv = glyph["advance"] * scale
            GL.glBegin(GL.GL_QUADS)
            GL.glTexCoord2f(glyph["uv_left"], glyph["uv_bottom"])
            GL.glVertex2f(cursor_x, cursor_y)
            GL.glTexCoord2f(glyph["uv_right"], glyph["uv_bottom"])
            GL.glVertex2f(cursor_x + adv, cursor_y)
            GL.glTexCoord2f(glyph["uv_right"], glyph["uv_top"])
            GL.glVertex2f(cursor_x + adv, cursor_y + line_h)
            GL.glTexCoord2f(glyph["uv_left"], glyph["uv_top"])
            GL.glVertex2f(cursor_x, cursor_y + line_h)
            GL.glEnd()
            cursor_x += adv

        GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
        GL.glDisable(GL.GL_TEXTURE_2D)

    def destroy(self) -> None:
        """Release all OpenGL textures."""
        for tid in self._textures.values():
            GL.glDeleteTextures(1, [tid])
        self._textures.clear()
