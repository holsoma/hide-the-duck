# B1 diagnostic slideshow

The workflow and presenter dashboard play the same 54-second film. Its six scenes introduce the training goals, show the Week 8 diagnostic evidence and finish with the blue-duck field note. Edit the scenes in `src/DiagnosticFilm.tsx`. The project imports the photos and fonts directly from `app/site/assets`.

To narrate the film, open `demo/#voiceover` on the project website and select **Record my voice**. The countdown gives you three seconds before the film and microphone recording start together. The on-screen reading script follows the English caption track. Download the dubbed video at the end. The browser chooses MP4 or WebM according to its encoder support. Each take stays local and publishing it is a separate step.

From this directory, install the pinned dependencies with `npm ci`. Run `npm run dev` to edit the composition in Remotion Studio.

To update the website assets, run `npm run film` and `npm run poster`. They write to `app/site/assets/walkthrough/`. If the scene timing or wording changes, update the English WebVTT track in that folder. Both pages use the exported media directly.
