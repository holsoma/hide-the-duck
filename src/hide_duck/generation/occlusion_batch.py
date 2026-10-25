"""Deterministic intentions for one reviewed pool of 150 FLUX.2 candidates.

These fields describe requested compositions, not measured image properties or
annotations. Human review must reject images that fail the requested geometry.
"""

from __future__ import annotations

from dataclasses import dataclass

CANDIDATE_COUNTS = {"partial": 45, "heavy": 45, "multiple": 30, "no-duck": 15, "ordinary": 15}
PROMPT_REVISION = "occlusion-v6"
SEED_START = 700001
INTENTION_FIELDS = (
    "occlusion_pattern",
    "pose",
    "visible_parts",
    "hidden_parts",
    "distance",
    "background",
    "clutter",
    "distractors",
    "placement",
    "framing",
    "truncation",
)
SCALES = {
    "extreme-close": "70 to 85 percent",
    "close": "40 to 55 percent",
    "medium": "20 to 30 percent",
    "wide": "10 to 14 percent",
    "extreme-wide": "4 to 6 percent",
}
PLACEMENTS = (
    "centre",
    "left",
    "right",
    "top",
    "bottom",
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
)


@dataclass(frozen=True)
class Occlusion:
    pattern: str
    pose: str
    visible: str
    hidden: str
    geometry: str
    anchor: str


# Each border composition exposes the actual outer contour at that border.
# Interior eye/body openings alone cannot anchor a concealed silhouette there.
PARTIAL = (
    Occlusion(
        "An upright book hides one side of the face and about half the body.",
        "Upright, facing the camera, with the base resting on the supporting surface.",
        "One eye, half the orange bill, one side of the chest and half the body.",
        "The other eye and the other half of the face, bill, chest and body.",
        "An opaque hardback book stands BETWEEN camera and duck. Its vertical right edge "
        "crosses the middle of the face and body, leaving one eye, half the bill and half "
        "the chest and body to its RIGHT. The book extends above the head; the duck does "
        "not look over its top.",
        "The complete duck's projected outline is centred in the photograph.",
    ),
    Occlusion(
        "A standing chopping board hides the right half while the left half protrudes.",
        "Leaning slightly left, supported by a folded cloth behind the board.",
        "One eye, half the bill, and the left half of the chest and body.",
        "The right side of the head, bill, chest and body.",
        "An opaque standing wooden board is BETWEEN camera and duck. Its LEFT vertical "
        "edge cuts through the face and body, exposing one eye, half the bill and about "
        "half the body to the LEFT. The board extends above the head and conceals the "
        "right side. The exposed outer bill contour is the leftmost point of the toy.",
        "The exposed leftmost bill tip is 1 to 2 percent of image width inside the LEFT "
        "border; all hidden anatomy extends to its right within the frame.",
    ),
    Occlusion(
        "A standing chopping board hides the left half while the right half protrudes.",
        "Leaning slightly right, supported by a folded cloth behind the board.",
        "One eye, half the bill, and the right half of the chest and body.",
        "The left side of the head, bill, chest and body.",
        "An opaque standing wooden board is BETWEEN camera and duck. Its RIGHT vertical "
        "edge cuts through the face and body, exposing one eye, half the bill and about "
        "half the body to the RIGHT. The board extends above the head and conceals the "
        "left side. The exposed outer bill contour is the rightmost point of the toy.",
        "The exposed rightmost bill tip is 1 to 2 percent of image width inside the RIGHT "
        "border; all hidden anatomy extends to its left within the frame.",
    ),
    Occlusion(
        "A finite diagonal strip hides the middle, with head and rear body on opposite sides.",
        "Rolled 45 degrees anticlockwise and supported against a folded cloth.",
        "The tilted head, one eye and bill above the strip, plus rear body and tail below it.",
        "The neck, chest and central body behind the strip.",
        "A finite opaque grey card strip stands BETWEEN camera and duck, running from "
        "lower left to upper right across the middle. Its opposite parallel long edges "
        "expose the tilted face above-left and the rear body and tail below-right. "
        "The strip hides the neck, chest and central body of the same intact duck.",
        "The highest exposed point of the head is 1 to 2 percent of image width below "
        "the TOP border; all concealed anatomy stays below it inside the frame.",
    ),
    Occlusion(
        "A tall box hides the head and front chest, exposing the rear half and base.",
        "Facing left, pitched forward 20 degrees on a narrow ledge, chest supported behind "
        "the box and rear base still touching the ledge; precariously balanced.",
        "The rounded rear half, moulded wing, curved tail and lowest rear base.",
        "The entire head, both eyes, orange bill, neck and front chest.",
        "A tall opaque box is BETWEEN camera and duck, hiding the entire head and front "
        "chest. Its right vertical edge exposes the rear half, moulded wing, tail and "
        "lowest rear base. No head peeks over the box. The rear base rests on a narrow "
        "ledge and the concealed chest is supported by the box corner.",
        "The lowest exposed rear base is 1 to 2 percent of image width above the BOTTOM "
        "border; the concealed front stays above it inside the frame.",
    ),
    Occlusion(
        "A diagonal card strip hides the centre while head and rear body remain exposed.",
        "Lying diagonally on its side, head upper left and tail lower right, resting on cloth.",
        "The outer crown, one eye and bill at upper left; the rear half and tail lower right.",
        "The lower neck, chest and central body behind the finite card strip.",
        "A finite opaque diagonal card strip is BETWEEN camera and the side-lying duck. "
        "Its upper-left long edge leaves the whole outer crown, one eye and orange bill "
        "exposed at upper left. The opposite edge exposes the rear half and tail lower "
        "right. The connected neck, chest and middle are concealed behind the strip.",
        "The exposed outer crown is 1 to 2 percent below the TOP border and exposed bill "
        "tip that distance inside the LEFT border, measured against image width. All "
        "hidden anatomy extends down and right within the frame.",
    ),
    Occlusion(
        "A diagonal card strip hides the centre while head and rear body remain exposed.",
        "Lying diagonally on its side, head upper right and tail lower left, resting on cloth.",
        "The outer crown, one eye and bill at upper right; the rear half and tail lower left.",
        "The lower neck, chest and central body behind the finite card strip.",
        "A finite opaque diagonal card strip is BETWEEN camera and the side-lying duck. "
        "Its upper-right long edge leaves the whole outer crown, one eye and orange bill "
        "exposed at upper right. The opposite edge exposes the rear half and tail lower "
        "left. The connected neck, chest and middle are concealed behind the strip.",
        "The exposed outer crown is 1 to 2 percent below the TOP border and exposed bill "
        "tip that distance inside the RIGHT border, measured against image width. All "
        "hidden anatomy extends down and left within the frame.",
    ),
    Occlusion(
        "Folded cloth covers half a rotated duck, exposing its face and belly on opposite sides.",
        "Rotated 150 degrees anticlockwise, head down-left and belly up-right, wedged in cloth.",
        "One eye and orange bill low on the left, plus about half the belly and a tail tip above.",
        "The other side of the head, neck, chest and central body.",
        "Opaque cloth folds support the nearly inverted duck and lie BETWEEN camera and "
        "toy. A broad diagonal opening exposes the outer face and bill down-left, and "
        "half the belly and tail up-right. The folds cover the other side of the head, "
        "neck, chest and central body. The exposed bill is the lowest and leftmost point.",
        "The exposed outer bill tip is 1 to 2 percent of image width above the BOTTOM "
        "border and inside the LEFT border. All concealed anatomy extends up and right "
        "inside the frame.",
    ),
    Occlusion(
        "A tall book hides the head and chest while the rear half projects beside it.",
        "Facing left, pitched forward 20 degrees on a narrow ledge, with rear base supported "
        "and concealed chest against a book corner; precariously balanced.",
        "The rounded rear half, moulded wing, curved tail and rear base.",
        "The whole head, eyes, bill, neck and front chest.",
        "An opaque upright book stands BETWEEN camera and duck, completely hiding the "
        "head and front chest. Its right edge leaves the rounded rear half, moulded wing, "
        "tail and rear base exposed. The tail tip is the rightmost contour and rear base "
        "the lowest. The book extends above the head; no face peeks over it.",
        "The exposed tail tip is 1 to 2 percent inside the RIGHT border and rear base "
        "that distance above the BOTTOM border, measured against image width. All hidden "
        "anatomy extends up and left within the frame.",
    ),
)

HEAVY = (
    Occlusion(
        "Two tall books conceal most of the duck, leaving a narrow vertical opening.",
        "Slightly tilted and wedged between books, with its base supported on the surface.",
        "One eye, a cheek patch, a small bill tip and a thin strip of the side of the body.",
        "The other eye, most of the head and bill, chest, wing, most of the body and tail.",
        "Two opaque upright books stand BETWEEN camera and duck and above its head. "
        "Their narrow gap exposes only one eye, a cheek patch, bill tip and thin body "
        "strip. Most of the outline is hidden. The books support the tilted toy without "
        "deforming it; no head rises over their tops.",
        "The complete duck's projected outline is centred in the photograph.",
    ),
    Occlusion(
        "A mug hides the middle and most of the head of a side-lying duck.",
        "Lying on its side, head left and tail right, resting directly on the surface.",
        "One eye and small bill tip at the left; tail tip and a small rear patch at the right.",
        "Most of the head, neck, chest, wing, belly and central body.",
        "An opaque blue mug is BETWEEN camera and a duck lying behind it, not inside it. "
        "A small face fragment with one eye and outer bill tip shows around the LEFT "
        "side; a curved tail tip and rear patch show around the RIGHT side. The mug hides "
        "most of the same connected toy. No head appears above its rim.",
        "The exposed outer bill tip is 1 to 2 percent of image width inside the LEFT "
        "border; all concealed anatomy extends to the right within the frame.",
    ),
    Occlusion(
        "A mug hides the middle and most of the head of a side-lying duck.",
        "Lying on its side, head right and tail left, resting directly on the surface.",
        "One eye and small bill tip at the right; tail tip and a small rear patch at the left.",
        "Most of the head, neck, chest, wing, belly and central body.",
        "An opaque blue mug is BETWEEN camera and a duck lying behind it, not inside it. "
        "A small face fragment with one eye and outer bill tip shows around the RIGHT "
        "side; a curved tail tip and rear patch show around the LEFT side. The mug hides "
        "most of the same connected toy. No head appears above its rim.",
        "The exposed outer bill tip is 1 to 2 percent of image width inside the RIGHT "
        "border; all concealed anatomy extends to the left within the frame.",
    ),
    Occlusion(
        "An opaque mug conceals the whole body and lower face below its rim.",
        "Upright and supported inside a plain mug, angled slightly towards the camera.",
        "The outer crown, one eye and a small orange bill tip above the rim.",
        "The lower face, neck, chest, wings, belly, base, body and tail inside the mug.",
        "The duck is physically supported INSIDE a deep opaque mug. Its rim crosses the "
        "face below one eye, exposing only the outer crown, that eye and a small bill "
        "tip. The mug is BETWEEN camera and the entire body and lower face. No yellow "
        "body or tail is visible through the opaque ceramic.",
        "The highest exposed outer crown is 1 to 2 percent of image width below the TOP "
        "border; all hidden anatomy remains below it within the frame.",
    ),
    Occlusion(
        "Cloth folds conceal a nearly inverted duck, leaving narrow face and belly fragments.",
        "Rotated 150 degrees clockwise, head down-right, wedged between supporting cloth folds.",
        "One eye and bill fragment low down, with a thin belly strip and tail tip above.",
        "Most of the head, neck, chest, wing and rounded body.",
        "Opaque cloth folds lie BETWEEN camera and a nearly inverted duck. A narrow "
        "diagonal opening reveals one eye and an outer bill tip low down, plus a thin "
        "belly strip and tail tip above. The folds hide most of the outline and support "
        "the intact toy. The exposed bill tip is its lowest point.",
        "The lowest exposed bill tip is 1 to 2 percent of image width above the BOTTOM "
        "border; all concealed anatomy extends upwards inside the frame.",
    ),
    Occlusion(
        "Thick cloth folds hide the lower face and body, exposing outer head and tail fragments.",
        "Lying diagonally on its side, head upper left and tail lower right, supported in cloth.",
        "The true outer crown, one eye, a cheek patch and bill tip upper left; a tail tip below.",
        "The lower cheek, most of the bill, neck, chest, wing, belly and rounded body.",
        "Thick opaque towel folds are BETWEEN camera and toy, hiding its lower cheek, "
        "most of the bill, neck, chest, wing, belly and body. Expose the TRUE OUTER CROWN, "
        "one eye, cheek patch and outer bill tip at upper left, and a tail tip in a "
        "separate opening lower right. These are parts of one connected duck.",
        "The exposed outer crown is 1 to 2 percent below the TOP border and outer bill "
        "tip that distance inside the LEFT border, measured against image width. All "
        "hidden anatomy extends down and right inside the frame.",
    ),
    Occlusion(
        "Thick cloth folds hide the lower face and body, exposing outer head and tail fragments.",
        "Lying diagonally on its side, head upper right and tail lower left, supported in cloth.",
        "The true outer crown, one eye, a cheek patch and bill tip upper right; a tail tip below.",
        "The lower cheek, most of the bill, neck, chest, wing, belly and rounded body.",
        "Thick opaque towel folds are BETWEEN camera and toy, hiding its lower cheek, "
        "most of the bill, neck, chest, wing, belly and body. Expose the TRUE OUTER CROWN, "
        "one eye, cheek patch and outer bill tip at upper right, and a tail tip in a "
        "separate opening lower left. These are parts of one connected duck.",
        "The exposed outer crown is 1 to 2 percent below the TOP border and outer bill "
        "tip that distance inside the RIGHT border, measured against image width. All "
        "hidden anatomy extends down and left inside the frame.",
    ),
    Occlusion(
        "Cloth folds hide most of an inverted duck, with small face and belly openings.",
        "Rotated 150 degrees anticlockwise, head down-left, wedged in supporting cloth folds.",
        "One eye and outer bill tip down-left; a thin belly strip and small tail tip above-right.",
        "Most of the head, neck, chest, wings and rounded body.",
        "Opaque cloth folds are BETWEEN camera and a nearly inverted duck. A narrow "
        "diagonal opening exposes one eye and the OUTER bill tip down-left, plus a thin "
        "belly strip and tail tip above-right. Most of the outline is concealed. The "
        "folds support the toy; the bill tip is its lowest and leftmost point.",
        "The exposed bill tip is 1 to 2 percent of image width inside the LEFT border "
        "and above the BOTTOM border. All hidden anatomy extends up and right inside "
        "the frame.",
    ),
    Occlusion(
        "A broad box hides the head and most of the body, leaving only the rear quarter.",
        "Facing left on a narrow ledge, pitched forward slightly with the rear base supported.",
        "A small rear-body patch, the curved tail tip and the lowest rear base.",
        "The whole head, both eyes, bill, neck, chest, wing and most of the body.",
        "A broad tall opaque box stands BETWEEN camera and duck. Its right vertical "
        "edge conceals the entire head, neck, chest, wing and most of the body. Only a "
        "small rounded rear patch, curved tail tip and lowest rear base project to its "
        "RIGHT. The base rests on the ledge; the hidden front is supported behind the "
        "box. No head peeks above it.",
        "The exposed tail tip is 1 to 2 percent inside the RIGHT border and rear base "
        "that distance above the BOTTOM border, measured against image width. All hidden "
        "anatomy extends up and left inside the frame.",
    ),
)

BACKGROUNDS = (
    "Kitchen worktop with cream stone splashback, stainless steel sink and stacked dishes.",
    "Study desk and shelf against a dark blue wall, with a tall window and notebooks.",
    "Laundry shelf with pale green wall, washing machine, hanging cloths and a basket.",
    "Garden potting bench with weathered fence, paving, terracotta pots and leafy plants.",
    "Bathroom counter with pale teal tiles, white basin, soap dish and folded face cloths.",
    "Garage workbench with grey roller door, red tool cabinet, storage boxes and cables.",
    "Picnic bench beside a gravel path, meadow, wooden fence and a woven basket.",
    "Bedroom desk with a rear shelf, pale striped wall, fabric bedhead and headphones.",
    "Hallway console with terracotta wall, grey floor tiles, coat rack and a storage basket.",
    "Dining table beside a cream wall, red checked curtain, window and plain plates.",
    "Workshop bench with brown pegboard, hanging steel tools, screw tray and wooden offcuts.",
    "Living-room side table with grey sofa, books, a brick wall and a plain plant pot.",
)
LIGHTING = (
    "soft side-window daylight",
    "bright overcast outdoor light",
    "warm indoor lamp light",
    "cool diffuse daylight",
    "late-afternoon light with soft shadows",
    "even overhead room light",
)
CLUTTER = {
    "low": "Keep only one or two separated background items, leaving clear open space.",
    "moderate": "Include several ordinary objects, spaced around the supporting surface.",
    "high": "Fill the background and nearby surface with many overlapping ordinary objects "
    "and varied textures, while keeping the specified visible duck fragments clear.",
}
DISTRACTORS = (
    "A natural lemon and a rectangular yellow washing-up sponge.",
    "A plain cylindrical yellow cup and a curved yellow shoehorn.",
    "A plain yellow tape measure and yellow tool handle.",
    "A natural curved banana and a plain yellow cylindrical bottle.",
    "A plain yellow plant pot and a small yellow ball.",
)
ORDINARY_POSES = (
    "Upright in left profile, with its complete base resting on the supporting surface.",
    "Upright in right profile, with its complete base resting on the supporting surface.",
    "Lying on its side with the whole connected head, bill, body, belly and tail visible.",
    "Rolled 45 degrees against a small support behind it, with its entire outline visible.",
    (
        "Pitched forward 20 degrees, precariously balanced on a narrow ledge with part of the "
        "base still supported and the whole outline visible."
    ),
    (
        "Viewed from a rear three-quarter angle, showing the rounded body, tail and one eye; "
        "its complete outline remains visible without any foreground obstruction."
    ),
)


def _ordinary_anchor(placement: str) -> str:
    if placement == "centre":
        return "Place the complete primary duck near the centre of the photograph."
    borders = " and ".join(part.upper() for part in placement.split("-"))
    return (
        f"Place the exposed outermost outline 1 to 2 percent of image width inside the {borders} "
        "border(s). Keep the whole silhouette within the frame, with the scene extending inward."
    )


def _framing(distance: str, anchor: str, multiple: bool) -> str:
    text = (
        f"The complete {'primary ' if multiple else ''}duck, including concealed parts, spans "
        f"{SCALES[distance]} of the square image width. {anchor} The complete projected silhouette "
        "would fit inside the frame if all occluders were removed. Do not clip any part at a border."
    )
    if distance == "extreme-wide":
        text += (
            " At 768 pixels this complete width is about 31 to 46 pixels. Take an extreme wide "
            "establishing photograph: the toy is a tiny incidental object and the environment "
            "fills most of the image. Do not enlarge the duck or add artificial blur or pixelation."
        )
    elif distance == "wide":
        text += " Show a broad view of the environment, keeping the toy small and recognisable."
    elif distance == "extreme-close":
        text += " This is an extreme close view; the primary toy fills most of the image width."
    if multiple:
        size = {"extreme-close": "8 to 12 percent", "close": "12 to 18 percent"}.get(
            distance, SCALES[distance]
        )
        text += (
            f" The complete secondary duck spans {size} of image width. Place it in a clear "
            "background area towards the opposite side, separated from the primary by a visible "
            "gap. Both complete silhouettes must fit in frame without overlapping each other."
        )
    return text


def _positive(condition: str, index: int) -> dict[str, str]:
    placement = PLACEMENTS[index % len(PLACEMENTS)]
    distance = tuple(SCALES)[index % len(SCALES)]
    if condition in {"partial", "heavy"}:
        occlusion = (PARTIAL if condition == "partial" else HEAVY)[index % len(PLACEMENTS)]
        pose, visible, hidden = occlusion.pose, occlusion.visible, occlusion.hidden
        pattern, geometry, anchor = occlusion.pattern, occlusion.geometry, occlusion.anchor
        amount = "40 to 50" if condition == "partial" else "70 to 85"
        geometry += (
            f" The opaque objects conceal approximately {amount} percent of its projected area."
        )
    else:
        pose = ORDINARY_POSES[index % len(ORDINARY_POSES)]
        visible = "The complete primary duck's unobstructed silhouette and all camera-facing parts."
        hidden, pattern, geometry = "none", "none", "No foreground object hides the primary duck."
        anchor = _ordinary_anchor(placement)
        if condition == "multiple":
            secondary = (HEAVY if index % 3 == 1 else PARTIAL)[index % len(PLACEMENTS)]
            pose = f"Primary: {pose} Secondary: {secondary.pose}"
            visible += f" Secondary: {secondary.visible}"
            hidden = f"Secondary only: {secondary.hidden}"
            pattern = f"The primary is unobstructed. Secondary: {secondary.pattern}"
            geometry += f" For the SECONDARY duck only: {secondary.geometry}"
    framing = _framing(distance, anchor, condition == "multiple")
    count = (
        "EXACTLY TWO separate physical yellow rubber ducks"
        if condition == "multiple"
        else ("EXACTLY ONE physical yellow rubber duck")
    )
    prompt = (
        f"{distance.upper()} VIEW, {placement.upper()} PLACEMENT. {framing} Show {count} matching "
        f"the reference toy design. Pose: {pose} {geometry} Preserve normal moulded proportions "
        "and connected anatomy, with visible physical support and contact shadows."
    )
    return {
        "occlusion_pattern": pattern,
        "pose": pose,
        "visible_parts": visible,
        "hidden_parts": hidden,
        "distance": distance,
        "placement": placement,
        "framing": framing,
        "truncation": "none",
        "prompt": prompt,
    }


def build_cases(reference_count: int = 10) -> list[dict]:
    """Return fresh case records, with balanced scales and rotating reference assignments."""
    if (
        isinstance(reference_count, bool)
        or not isinstance(reference_count, int)
        or reference_count < 1
    ):
        raise ValueError("reference_count must be a positive integer")
    cases = []
    for condition_index, (condition, count) in enumerate(CANDIDATE_COUNTS.items()):
        for index in range(count):
            number = len(cases)
            background = BACKGROUNDS[
                (index * 5 + index // 9 + condition_index * 3) % len(BACKGROUNDS)
            ]
            clutter = tuple(CLUTTER)[(index // 5 + index % 5 + condition_index) % len(CLUTTER)]
            distractors = "none"
            if condition == "no-duck" or (index + condition_index) % 2 == 0:
                distractors = DISTRACTORS[(index + index // 5 + condition_index) % len(DISTRACTORS)]
            if condition == "no-duck":
                view = ("close", "medium", "wide")[index % 3]
                framing = (
                    f"A {view} environmental photograph of the supporting surface and its setting."
                )
                case = {
                    "occlusion_pattern": "not-applicable",
                    "pose": "not-applicable",
                    "visible_parts": "none",
                    "hidden_parts": "none",
                    "distance": "not-applicable",
                    "placement": "not-applicable",
                    "framing": framing,
                    "truncation": "not-applicable",
                    "prompt": f"NO DUCKS ANYWHERE. {framing} Use the reference only to identify what "
                    "must be absent: remove every duck completely, including hidden or partly "
                    "visible ducks. Show zero duck toys, birds, duck-shaped objects, duck pictures, "
                    "duck logos or duck reflections. Replace the reference background entirely. "
                    "This is an ordinary empty-of-ducks environment.",
                }
            else:
                case = _positive(condition, index)
            clutter_instruction = CLUTTER[clutter]
            if condition == "no-duck":
                clutter_instruction = clutter_instruction.replace(
                    ", while keeping the specified visible duck fragments clear", ""
                )
            environment = f" Setting: {background} {clutter_instruction}"
            if distractors != "none":
                environment += (
                    f" Include these separate distractors: {distractors} They have no faces, eyes, "
                    "bills, animal shapes or duck-like arrangements."
                )
                if condition != "no-duck":
                    environment += " Keep distractors away from the specified visible duck parts."
            lighting = LIGHTING[(index // 5 + condition_index) % len(LIGHTING)]
            # Outdoor illumination does not make sense inside a windowless room.
            if lighting == "bright overcast outdoor light" and not any(
                word in background for word in ("Garden", "Picnic")
            ):
                lighting = "bright overcast light through a nearby window"
            if any(word in background for word in ("Garden", "Picnic")):
                lighting = lighting.replace("side-window daylight", "daylight")
                lighting = lighting.replace("indoor lamp light", "outdoor lamp light")
                lighting = lighting.replace("overhead room light", "overcast daylight")
            environment += f" Use {lighting} and natural camera detail."
            if condition != "no-duck":
                environment += (
                    " Replace the reference background. Include no extra ducks, duck depictions, "
                    "reflections or detached body parts. Keep the requested size and position."
                )
            case.update(
                id=f"v6-{condition}-{index + 1:03d}",
                seed=SEED_START + number,
                condition=condition,
                # Each block uses every reference once, then rotates its mapping to scales.
                reference_index=(number % reference_count + number // reference_count)
                % reference_count,
                background=background,
                clutter=clutter,
                distractors=distractors,
                prompt=case["prompt"] + environment,
            )
            cases.append(case)
    return cases
