# Nyame's eyes on The web: design (as built)

## Why
Nyame is the sky god who sees everything. On The web he should feel present and watching, without the rest of
the site feeling busy.

## What changed (src/nebula_view.py, src/views/web_page.py)
- Two giant 3D eyes sit behind the nebula, in Nyame's gold (iris #fff3c4, #f7c95a, #b8701a; glow #f4b942).
  Each is a dark glass ball with the iris painted on its surface, so it slides and squashes as it turns.
  They follow the mouse anywhere on the page, look at whatever is clicked, and blink now and then.
  They replace the small eyes that used to appear only after a click.
- Clicking a point: Nyame's hands of light come down under his eyes, strings drop onto the point, and the view
  pulls it into focus beside the read-out panel. This replaces the finger of light.
- Calmer page: no Customize panel, no Focus button, no stats line, a short hint, no duplicate "Main topic" box.
  The "why Nyame thinks so" lines are folded into an expander under the case box.
- Phones: the read-out takes the bottom half, so the eyes and hands stay in view above it.

## Not done, on purpose
- No eyes or hand animation on any other page (an earlier all-pages version was removed at Eric's request).
