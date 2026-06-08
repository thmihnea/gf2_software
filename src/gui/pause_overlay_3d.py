"""Pause overlay (crosshair) for the 3d canvas."""

from OpenGL import GL

from gui.font_renderer import FontRenderer


class PauseOverlay3D:
    """Draw the dimmed pause card in screen space."""

    def draw(
        self,
        width: int,
        height: int,
        font_renderer: FontRenderer | None,
        title: str,
        hint: str,
    ) -> None:
        """Draw the pause overlay over the current 3D frame."""
        width = max(1, width)
        height = max(1, height)

        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glOrtho(0, width, height, 0, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_LIGHTING)

        GL.glColor4f(0.05, 0.06, 0.10, 0.55)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(0, 0)
        GL.glVertex2f(width, 0)
        GL.glVertex2f(width, height)
        GL.glVertex2f(0, height)
        GL.glEnd()

        # Measure the text to size the card
        if font_renderer is not None:
            title_w = font_renderer.measure_text_width(title, "large")
            hint_w = font_renderer.measure_text_width(hint, "small")
            card_width = max(title_w, hint_w) + 60.0
        else:
            card_width = 300.0
        card_height = 96.0

        card_x = (width - card_width) * 0.5
        card_y = (height - card_height) * 0.5
        GL.glColor4f(0.12, 0.13, 0.20, 0.92)
        GL.glBegin(GL.GL_QUADS)
        GL.glVertex2f(card_x, card_y)
        GL.glVertex2f(card_x + card_width, card_y)
        GL.glVertex2f(card_x + card_width, card_y + card_height)
        GL.glVertex2f(card_x, card_y + card_height)
        GL.glEnd()

        GL.glColor4f(0.60, 0.40, 1.00, 0.85)
        GL.glLineWidth(1.5)
        GL.glBegin(GL.GL_LINE_LOOP)
        GL.glVertex2f(card_x, card_y)
        GL.glVertex2f(card_x + card_width, card_y)
        GL.glVertex2f(card_x + card_width, card_y + card_height)
        GL.glVertex2f(card_x, card_y + card_height)
        GL.glEnd()

        if font_renderer is not None:
            self._draw_text(
                font_renderer,
                title,
                card_x,
                card_y + 36.0,
                card_width,
                "large",
            )
            self._draw_text(
                font_renderer,
                hint,
                card_x,
                card_y + 64.0,
                card_width,
                "small",
            )

        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPopMatrix()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPopMatrix()

    @staticmethod
    def _draw_text(
        font_renderer: FontRenderer,
        text: str,
        x: float,
        baseline_y: float,
        box_width: float,
        size: str,
    ) -> None:
        """Draw horizontally centred, upright text inside the card."""
        text_width = font_renderer.measure_text_width(text, size)
        text_x = x + (box_width - text_width) * 0.5
        GL.glColor4f(0.92, 0.94, 0.99, 1.0)
        GL.glPushMatrix()
        GL.glTranslatef(text_x, baseline_y, 0.0)
        GL.glScalef(1.0, -1.0, 1.0)
        font_renderer.draw_text(text, 0.0, 0.0, size)
        GL.glPopMatrix()
