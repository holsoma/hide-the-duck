# B1 diagnostic slideshow

The workflow and presenter dashboard share a 36-second diagnostic film. It follows false alarms and repeated misses across real setups and ends with the Week 8 masking experiment. Edit the scenes in `src/DiagnosticFilm.tsx`. The project imports the photos and fonts directly from `app/site/assets`.

Use `app/site/assets/walkthrough/b1-diagnosis.vtt` as the timed narration script for a separate voice recording. Both website players display those lines as English captions by default.

From this directory, install the pinned dependencies with `npm ci`. Run `npm run dev` to edit the composition in Remotion Studio.

To update the website assets, run `npm run film` and `npm run poster`. They write to `app/site/assets/walkthrough/`. If the scene timing or wording changes, update the English WebVTT track in that folder. Both pages use the exported media directly.
