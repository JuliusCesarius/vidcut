# How vidcut works

1. Chapters: ffmpeg's scene score finds big picture changes. The biggest ones,
   at least `--min-chapter` seconds apart, become chapter boundaries.
2. Idle: ffmpeg's freezedetect finds stretches where the screen doesn't change
   for `--min-idle` seconds.
3. Render: kept chapters minus idle stretches (keeping `--pad` seconds of each)
   are joined in one pass, then sped up evenly to fit `--target`, capped at
   `--max-speed`.
