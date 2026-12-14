# Drawing verification images

Before/after evidence for the main drawing cleanup in issues #54 and #55, and
for the pitch-point detail view in issue #56.

- `issues-54-55-before.png`: v0.5.0 window. The drawing still shows the
  “小齿轮/大齿轮” names, the five reference-circle families and their legend.
- `issues-54-55-after.png`: this branch. The drawing shows only the tooth
  profiles, the pitch point, the centre distance and the `z`/`x` labels; the
  legend contains only the pitch point.

Both were captured from the default assignment pair in a 1920 × 1230 window.
The before image is 1920 × 1230; the after image was grabbed at a 1.5 device
pixel ratio (2564 × 1571).  The after image is also used as
`docs/manual/images/main-window.png`.
## Issue #56: pitch-point detail view

- `issues-56-before.png`: the clean main view from #54/#55, with no detail view.
- `issues-56-after.png`: the default 10 × 7 in figure at 100 dpi. The upper-right
  inset shows both tooth outlines, the pitch point `P`, all five reference-circle
  families and a compact `d_a`/`d_f`/`d`/`d_b`/`d′` legend. The main view still
  has no circles and no gear names.

The two #56 images are drawing-only figures (`gear_pair_figure`), not window
grabs, so they can be regenerated without a display.
