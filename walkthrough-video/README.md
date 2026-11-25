# B1 diagnostic slideshow

The public workflow opens with a 48-second diagnostic film. It follows false alarms and repeated misses across real setups and ends with the Week 8 masking experiment. Edit the scenes in `src/DiagnosticFilm.tsx`. The project imports the photos and fonts directly from `app/site/assets`.

The narration in `public/b1-narration.flac` combines the presenter’s recording with four linking lines synthesised locally using the presenter’s voice as a reference. The linking lines play at 1.10× their original speed. The English captions in `app/site/assets/walkthrough/b1-diagnosis.vtt` follow the recorded words and appear by default in the workflow player.

From this directory, install the pinned dependencies with `npm ci`. Run `npm run dev` to edit the composition in Remotion Studio.

To update the website assets, run `npm run film` and `npm run poster`. They write to `app/site/assets/walkthrough/`. If the scene timing or wording changes, update the English WebVTT track in that folder. The presenter desk runs the local workflow without a video player.

## Photographic chapters

`B1-Batch-Evidence` is a three-frame Remotion composition. Frames 0, 1 and 2 supply the generation, review and decision plates. The website supplies their captions as responsive HTML. For example, from this directory run `npx remotion still B1-Batch-Evidence ../app/site/assets/walkthrough/b1-review.jpg --frame=1`. Use filenames `b1-generate.jpg` and `b1-decide.jpg` for frames 0 and 2.
