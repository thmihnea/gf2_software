"""Font atlas renderer using wx fonts – GLUT‑free, DPI‑aware, cross‑platform."""

import wx
from OpenGL import GL


class FontRenderer:
    """Pre‑renders ASCII glyphs into an OpenGL texture and draws them."""

    def __init__(self, scale_factor: float = 1.0) -> None:
        """Initialize font renderer with two sizes."""
        self.scale_factor = max(scale_factor, 0.5)
        self._textures = {}
        self._glyphs = {}
        self._atlas_size = {}
        self._build_atlas("small", 12)
        self._build_atlas("large", 18)

    def _build_atlas(self, tag: str, logical_size: int) -> None:
        chars = [chr(i) for i in range(32, 127)]
        target_px = int(logical_size * self.scale_factor)

        # System default font with pixel size
        font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
        font.SetPixelSize(wx.Size(0, target_px))

        bmp = wx.Bitmap(1, 1)
        dc = wx.MemoryDC(bmp)
        dc.SetFont(font)
        widths_px = [dc.GetTextExtent(ch)[0] for ch in chars]
        height_px = dc.GetTextExtent("A")[1] + 4
        dc.SelectObject(wx.NullBitmap)

        # Try scalable faces
        if any(w <= 0 for w in widths_px) or height_px <= 4:
            font = None
            for face in ("Sans", "DejaVu Sans", "Liberation Sans", "Arial"):
                font = wx.Font(wx.FontInfo().FaceName(face).PixelSize(target_px))
                if font.IsOk():
                    break
            if font is None or not font.IsOk():
                font = wx.Font(wx.FontInfo().PointSize(int(logical_size)))

            bmp = wx.Bitmap(1, 1)
            dc = wx.MemoryDC(bmp)
            dc.SetFont(font)
            widths_px = [dc.GetTextExtent(ch)[0] for ch in chars]
            height_px = dc.GetTextExtent("A")[1] + 4
            dc.SelectObject(wx.NullBitmap)

        if any(w <= 0 for w in widths_px) or height_px <= 4:
            raise RuntimeError(f"Font atlas {tag}: all glyphs have zero width")

        total_width_px = sum(widths_px) + len(widths_px) * 2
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
            dc.DrawText(ch, x_px + 1, 0)
            adv_logical = (w_px + 2) / self.scale_factor
            glyphs.append(
                {
                    "character": ch,
                    "uv_left": x_px / total_width_px,
                    "uv_right": (x_px + w_px + 2) / total_width_px,
                    "uv_top": 1.0,
                    "uv_bottom": 0.0,
                    "advance": adv_logical,
                }
            )
            x_px += w_px + 2
        dc.SelectObject(wx.NullBitmap)

        # Convert to RGBA using red‑channel intensity as alpha.
        img = bitmap.ConvertToImage()
        rgb = img.GetData()
        w_px = img.GetWidth()
        h_px = img.GetHeight()
        row_size = w_px * 4
        rgba = bytearray(row_size * h_px)

        for y_src in range(h_px):
            y_dst = h_px - 1 - y_src
            src_offset = y_src * w_px * 3
            dst_offset = y_dst * row_size
            for x_px in range(w_px):
                intensity = rgb[src_offset + x_px * 3]
                rgba[dst_offset + x_px * 4] = 255
                rgba[dst_offset + x_px * 4 + 1] = 255
                rgba[dst_offset + x_px * 4 + 2] = 255
                rgba[dst_offset + x_px * 4 + 3] = intensity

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
        self._glyphs[tag] = glyphs
        self._atlas_size[tag] = (w_px, h_px)

    def draw_text(self, text: str, x: float, y: float, size: str = "small") -> None:
        """Draw a string at the given world position."""
        if size not in self._textures:
            return

        GL.glEnable(GL.GL_TEXTURE_2D)
        GL.glBindTexture(GL.GL_TEXTURE_2D, self._textures[size])
        GL.glTexEnvi(GL.GL_TEXTURE_ENV, GL.GL_TEXTURE_ENV_MODE, GL.GL_MODULATE)

        glyphs = self._glyphs[size]
        cursor_x = x
        cursor_y = y
        line_h = self._atlas_size[size][1] / self.scale_factor

        for ch in text:
            if ch == "\n":
                cursor_x = x
                cursor_y -= line_h
                continue
            glyph = next((g for g in glyphs if g["character"] == ch), None)
            if glyph is None:
                continue
            adv = glyph["advance"]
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
