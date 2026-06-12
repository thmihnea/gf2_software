"""Screen-space crosshair overlay for the 3D waveform canvas."""

from OpenGL import GL


class CrosshairOverlay3D:
    """Draw a small central crosshair when the camera is active."""

    @staticmethod
    def draw(width: int, height: int) -> None:
        """Render a white crosshair at the screen centre."""
        width = max(1, width)
        height = max(1, height)

        cx = width // 2
        cy = height // 2
        half = 8

        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glOrtho(0, width, height, 0, -1, 1)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPushMatrix()
        GL.glLoadIdentity()
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_LIGHTING)

        GL.glColor4f(1.0, 1.0, 1.0, 0.75)
        GL.glLineWidth(1.5)
        GL.glBegin(GL.GL_LINES)
        # horizontal arm
        GL.glVertex2f(cx - half, cy)
        GL.glVertex2f(cx + half, cy)
        # vertical arm
        GL.glVertex2f(cx, cy - half)
        GL.glVertex2f(cx, cy + half)
        GL.glEnd()

        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glPopMatrix()
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glPopMatrix()
