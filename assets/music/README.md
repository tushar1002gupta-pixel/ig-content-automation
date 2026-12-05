# Background music

Drop one or more royalty-free `.mp3` files here (any filename). The
pipeline picks the first file it finds and mixes it under the
voiceover at a low, ducked volume (see `video.music_volume` in
`config.yaml`).

Free, safe-to-use sources (check each track's specific license before
uploading to Instagram):

- YouTube Audio Library (studio.youtube.com -> Audio Library) — free,
  many tracks need no attribution.
- Instagram's own built-in Reels audio library — if you add music
  directly in the Instagram app after uploading instead of baking it
  into the video here, you can skip this folder entirely and leave the
  reel silent-but-captioned, or lower `music_volume` to 0.

If this folder is empty, the pipeline just skips background music and
ships the reel with voiceover + subtitles only — nothing breaks.
