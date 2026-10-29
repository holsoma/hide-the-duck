# Website direction

## Brief

The site explains a rubber-duck detection research project to teammates and reviewers. Workflow is the home page. The team plan is a secondary, published account of available evidence, upcoming collection and the sequence of decisions. It is not a personal task tracker. Preserve historical experiments, counts, provenance and tools. UK English; no invented results or completion percentages.

Stack: existing static HTML, CSS and JavaScript, exported by `app/export_site.py` to GitHub Pages. No framework migration or animation dependencies are needed for this reading-led page.

## Concepts considered

Scores are originality / fit / feasibility / portability, each out of five; lower portability is better.

| Territory | Concept and anchor | Signature, emotion and screenshot | Scores |
| --- | --- | --- | --- |
| Research material | A duck capture contact sheet. The plan requires eight controlled photographs of each independent setup. | Eight illustrated frames expose what changes and what stays fixed. Concrete and approachable; a whole capture recipe in one frame. | 4 / 5 / 5 / 1 |
| Working process | Evidence moves through four separate data roles. Training, diagnostics, validation and final test have different permissions. | Four lanes visibly separate learning, investigation, selection and final measurement. Order and care; the role allocation chart. | 3 / 5 / 5 / 2 |
| Project identity | Hide and reveal the duck. Occlusion was the original hypothesis, now one of several conditions to investigate. | A visibility comparison reveals the limit of an occlusion-only approach. Curiosity; the same silhouette under several conditions. | 4 / 3 / 4 / 2 |

Choose the capture contact sheet: it turns the team's exact next collection into usable visual instructions. Use the four-role diagram to support it, not as a second visual theme.

## Concept card

Idea: Make the next research cycle as easy to read as a sheet of labelled photographs.
Metaphor: A capture contact sheet with an evidence record alongside it.
Signature: Eight consistent schematic views of one setup, with deliberate differences in light, visibility, scale and target presence.
Emotion: Know where the project stands and what needs collecting.
Motion verb: Settle into place. Native disclosures and short underline/fill feedback; no scroll theatre.
Screenshot: The eight-shot diagnostic recipe with the ten-groups-by-eight-photos total.

## System

Keep the established Barlow Condensed display face and DM Sans body face, locally supplied with licences. Display 48 to 88 px, leading 0.98; section headings 36 to 58 px; body 16 px, leading 1.6; captions 12 to 14 px. Dates and real counts use tabular figures.

Palette roles retain the site's two themes. Dark ground #13221c, light ground #f0f1e8, dark ink #183027, light ink #edf0df, secondary text from existing theme variables. Add duck yellow #e8c655 for the immediate collection focus, with dark ink; blue #8db3c4 for validation diagrams. Lines follow existing theme variables. Real project photographs supply the remaining colour.

Desktop uses a 12-column underlying alignment, with 32 px outer gutters and 24 px gaps. Phone uses a single reading column and a two-column shot sheet. Media has a 4 px radius; pills are reserved for status and existing controls. Section spacing alternates 56, 80 and 100 px.

Composition:

```
Hero       [team plan / date                         ]
           [large statement 7 cols][real photo 5 cols]
           [current focus         ][evidence caption]
Progress   [intro][B0 -> diagnose -> B1 -> compare -> test]
           [open evidence record / expandable detail]
Allocation [395 total][four separate role/count lanes]
           [capture group explanation + exact counts]
Diagnostic [one setup / eight shots][10 x 8 = 80]
           [01][02][03][04]
           [05][06][07][08]
Training   [4 ordinary | 3 challenging | 1 negative]
           [collection instructions / varied text columns]
Validation [B1 / general / targeted -> 50 real validation]
Final test [100 sealed][allocation + use restrictions]
Reuse      [100 existing -> review -> two 40-image batches]
Footer     [return to workflow][historical evidence]
```

Navigation has two page destinations, Workflow then Team plan, followed by a labelled tools group. Gallery and Experiments belong only in the Workflow page contents. The logo and site root open Workflow. Existing direct anchors remain valid.

The page stays still at rest, intentionally: it is a dated research record, not a live monitor. New visuals are semantic HTML and SVG, readable without JavaScript. Reduced motion disables smooth scrolling and decorative transitions. No isometric figure is planned because a flat contact sheet better explains framing and occlusion.

Genericness check: replace repeated equal status cards with a connected research sequence, real photographs and a precise eight-frame recipe. No decorative percentages, fake model predictions, invented dates or new placeholder imagery.

## Validation and publishing

Check an exported production snapshot, desktop and phone widths, both colour themes, keyboard navigation, no horizontal page overflow, preserved anchor links, static SVG accessibility and existing navigation/export tests. Use two independent screenshot critiques. Record measurement limits honestly; do not claim unmeasured performance or accessibility scores.

The user has already authorised maintaining and publishing this GitHub Pages site. Publish the checked change through its existing main-branch Pages workflow.

## Review record

Two fresh independent screenshot reviews were completed. The first gave 7.12/10 and the second 7.4/10 on the supplied visual and interaction evidence. Changes from those reviews include a genuine rear-view illustration, both variants for shot 07, shorter validation and reuse instructions, collection workloads beside each data role, reduced anchor spacing, a definition of B0 and a shorter phone headline. These are design estimates, not an Awwwards award or a complete technical audit.

Verified: desktop and phone layouts, dark and light themes, no horizontal page overflow, working native disclosures, menu Escape/focus restoration, root URL opening Workflow, section anchors staying within Workflow, retained experiment chronology, loaded annotator and detector pages, image alternative text and dimensions, unique anchors and one main heading. Sampled light-theme text contrast is 5.07:1 or higher. Existing navigation and export tests pass; the exported link audit checks 125 local links/assets across four pages. All seven evidence records are retained. No task completion controls were added.

Limits: no throttled LCP/CLS or FPS benchmark, no full automated axe scan, and no browser-emulated reduced-motion pass. The new page is static at rest and its reduced-motion CSS disables transitions and smooth scrolling. Future collected diagnostic examples could replace schematics once real evidence exists; keep the current illustrations clearly identified as a framing guide until then. There are no invented photos, results or placeholder credentials.

Build a fresh preview with `python app/export_site.py --output outputs/<new-preview-directory>`, then serve that directory with `python -m http.server --directory outputs/<new-preview-directory>`. The existing Pages workflow builds and deploys changes pushed to main. Edit `app/site/collection-plan.html` for published progress, and keep its counts consistent with `docs/collection-plan.md`.
