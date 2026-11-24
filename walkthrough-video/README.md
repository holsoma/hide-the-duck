# B1 diagnostic slideshow

The workflow and presenter dashboard play the same 45-second silent film. Its five scenes use the published Week 8 diagnostic crops. Edit the scenes in `src/DiagnosticFilm.tsx`. The project imports the photos and fonts directly from `app/site/assets`.

From this directory, install the pinned dependencies with `npm ci`. Run `npm run dev` to edit the composition in Remotion Studio.

To update the website assets, run `npm run film` and `npm run poster`. They write to `app/site/assets/walkthrough/`. If the scene timing or wording changes, update the English WebVTT track in that folder. Both pages use the exported media directly.
