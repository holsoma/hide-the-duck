"""Separate synthetic validation compositions, never a reuse of the training cases."""

from __future__ import annotations

from hide_duck.generation.occlusion_batch import INTENTION_FIELDS, PLACEMENTS, SCALES

CANDIDATE_COUNTS = {"partial": 23, "heavy": 23, "multiple": 15, "no-duck": 7, "ordinary": 7}
APPROVED_COUNTS = {"partial": 15, "heavy": 15, "multiple": 10, "no-duck": 5, "ordinary": 5}
PROMPT_REVISION = "synthetic-validation-v1"
SEED_START = 800001

BACKGROUNDS = (
    "A pottery studio turntable beside a plaster wall, clay bowls and wooden sculpting tools.",
    "A music rehearsal room bench with instrument cases, a keyboard stand and acoustic panels.",
    "A cafe clearing station with a red metal rack, saucers and a frosted glass partition.",
    "A shoe shop display plinth above grey carpet, leather shoes and a plain wall display.",
    "A greenhouse irrigation bench with frosted glass panes, seed trays and watering tubes.",
    "A sewing room cutting table beside fabric rolls, a dress form and a cork noticeboard.",
    "A roof terrace concrete seat beside a square planter, railings and distant buildings.",
    "A parcel collection counter with pigeonholes, wrapping paper and a green partition.",
    "A camping site folding stool beside a tent, a sleeping roll and pine needles.",
    "An art supplies shop shelf with paint tubes, brush jars and blank canvas boards.",
)
CLUTTER = {
    "low": "Leave open space with only two separated background objects.",
    "moderate": "Include several spaced objects on the supporting surface.",
    "high": "Include many overlapping background objects and textures, keeping the stated visible parts clear.",
}
DISTRACTORS = (
    "a yellow tennis ball and a plain yellow rubber glove",
    "a yellow crayon and an unmarked yellow cylindrical flask",
    "a yellow measuring tape and a rectangular yellow eraser",
    "a yellow clothes peg and a plain yellow soap bar",
)


def _occlusion(placement: str, heavy: bool) -> dict[str, str]:
    """Choose geometry whose exposed outer contour can actually reach the named borders."""
    left = "left" in placement
    side, other = ("LEFT", "RIGHT") if left else ("RIGHT", "LEFT")
    if placement in {"centre", "left", "right"}:
        pose = f"Upright with a slight sideways lean towards the {side}, base supported."
        if heavy:
            pattern = "Two offset opaque paint tins leave a narrow side opening."
            visible = "One eye, a bill tip, a small cheek patch and a thin side-body strip."
            hidden = "Most of the head, neck, chest, wing, belly and tail."
            geometry = (
                f"Two tall opaque paint tins stand BETWEEN camera and duck, hiding most of it. "
                f"A narrow opening at their {side} edges reveals one eye, an outer bill tip, "
                "a cheek patch and a thin body strip. Both tins rise above the head. "
                f"The bill is the {side}most contour; hidden anatomy extends {other}wards."
            )
        else:
            pattern = "A tall opaque paint tin hides one side of the face and body."
            visible = "One eye, half the bill and about half the chest and body."
            hidden = "The other eye and the other side of the face, chest and body."
            geometry = (
                f"A tall opaque paint tin stands BETWEEN camera and duck. Its {side} edge "
                f"crosses the face and body, exposing one eye, half the bill and half the "
                f"body to the {side}. The tin extends above the head. The outer bill tip "
                f"is the {side}most point; concealed anatomy extends {other}wards."
            )
        anchor = f"The exposed outer bill tip lies near the {side} border."
    elif placement == "top":
        pose = "Upright and physically supported inside a terracotta flowerpot."
        pattern = "The opaque flowerpot front hides the lower part of the duck."
        if heavy:
            visible = "The outer crown, one eye and a small orange bill tip above the rim."
            hidden = "The lower face, neck, entire body, wing, base and tail."
            geometry = (
                "A deep opaque terracotta flowerpot is BETWEEN camera and duck. Its rim "
                "crosses the face below one eye. Only the crown, eye and a small bill tip "
                "show above it; the body and tail are concealed inside."
            )
        else:
            visible = "The complete head, bill, neck, upper chest and upper half of the body."
            hidden = "The lower body, base and tail behind the pot front."
            geometry = (
                "A shallow opaque terracotta flowerpot is BETWEEN camera and duck. "
                "Its rim crosses the middle of the body, exposing the full head, bill, "
                "neck, chest and upper body above it while hiding the lower body."
            )
        anchor = "The exposed outer crown is the highest point, near the TOP border."
    elif placement == "bottom":
        pose = "Facing left and pitched forward on a narrow ledge, with rear base supported."
        pattern = "A tall tool pouch hides the head and front body, leaving the rear exposed."
        visible = (
            "A small rounded rear patch, curved tail tip and lowest rear base."
            if heavy
            else "The rounded rear half, moulded wing, curved tail and lowest rear base."
        )
        hidden = "The entire head, both eyes, bill, neck and front chest."
        if heavy:
            hidden += " The wing and most of the body are hidden too."
        geometry = (
            "An upright opaque zipped tool pouch stands BETWEEN camera and duck, fully "
            "hiding its head and front. The pouch extends above the hidden head. "
            + (
                "Only a small rear patch, tail tip and lowest rear base project to its RIGHT. "
                if heavy
                else "The rear half, wing, tail and lowest rear base project to its RIGHT. "
            )
            + "The rear base touches the ledge and the concealed chest has support behind the pouch."
        )
        anchor = "The exposed rear base is the lowest point, near the BOTTOM border."
    elif placement.startswith("top-"):
        pose = f"Lying diagonally on its side, head upper {side}, rear body lower {other}."
        pattern = "A broad opaque canvas strap crosses a supported side-lying duck."
        visible = (
            "The outer crown, one eye and outer bill tip; a tail tip in a second opening."
            if heavy
            else "The tilted head, one eye and bill; the rounded rear half and tail."
        )
        hidden = "The neck, chest and middle of the body."
        if heavy:
            hidden += " Most of the cheek, bill, wing and rounded body are also hidden."
        geometry = (
            f"An opaque canvas strap lies diagonally BETWEEN camera and the duck, covering "
            f"its middle. Its opposite edges expose the OUTER crown, one eye and outer bill "
            f"tip upper {side}, and {'only a tail tip' if heavy else 'the rear half and tail'} "
            f"lower {other}. The connected body remains behind the strap, supported on a "
            "folded rubber mat. The strap does not deform the toy."
        )
        anchor = (
            f"The outer crown is near TOP and the outer bill tip near {side}; "
            f"all concealed anatomy extends down and {other}wards inside the image."
        )
    else:
        pose = f"Rotated nearly upside down, head down-{side}, wedged in folded kraft paper bags."
        pattern = "Opaque paper folds cover a nearly inverted duck with a diagonal opening."
        visible = (
            "One eye and outer bill tip low down; a thin belly strip and tail tip above."
            if heavy
            else "One eye and the orange bill low down; half the belly and tail above."
        )
        hidden = "The other side of the head, neck, chest and central body."
        if heavy:
            hidden += " Most of the cheek, bill and belly are also concealed."
        geometry = (
            f"Opaque folded kraft paper bags support a nearly inverted duck and stand "
            f"BETWEEN camera and toy. A {'narrow' if heavy else 'broad'} diagonal opening "
            f"exposes one eye and outer bill tip down-{side}, with "
            f"{'a thin belly strip' if heavy else 'half the belly'} and tail tip above-{other}. "
            "The exposed bill tip is the lowest point; keep the toy connected behind the folds."
        )
        anchor = (
            f"The outer bill tip is near BOTTOM and {side}; all concealed anatomy extends "
            f"up and {other}wards inside the image."
        )
    if placement == "centre":
        anchor = "Centre the complete projected duck silhouette."
    amount = "70 to 85" if heavy else "40 to 50"
    geometry += f" Hide approximately {amount} percent of the projected duck area."
    return {
        "occlusion_pattern": pattern,
        "pose": pose,
        "visible_parts": visible,
        "hidden_parts": hidden,
        "geometry": geometry,
        "anchor": anchor,
    }


def build_cases(reference_count: int = 10) -> list[dict]:
    """Return 75 fixed validation requests, disjoint from the v6 training plan."""
    if type(reference_count) is not int or reference_count < 1:
        raise ValueError("reference_count must be a positive integer.")
    cases = []
    for condition_index, (condition, count) in enumerate(CANDIDATE_COUNTS.items()):
        for index in range(count):
            number = len(cases)
            placement = PLACEMENTS[(index + condition_index * 2) % len(PLACEMENTS)]
            distance = tuple(SCALES)[index % len(SCALES)]
            background = BACKGROUNDS[(index * 3 + condition_index) % len(BACKGROUNDS)]
            clutter = tuple(CLUTTER)[(index // 5 + index % 5 + condition_index) % 3]
            distractors = (
                DISTRACTORS[(index + condition_index) % len(DISTRACTORS)]
                if condition == "no-duck" or (index + condition_index) % 2 == 0
                else "none"
            )
            if condition == "no-duck":
                frame = f"A {('close', 'medium', 'wide')[index % 3]} photograph of the environment."
                intention = {
                    "occlusion_pattern": "not-applicable",
                    "pose": "not-applicable",
                    "visible_parts": "none",
                    "hidden_parts": "none",
                }
                distance = placement = "not-applicable"
                truncation = "not-applicable"
                prompt = (
                    f"ZERO DUCKS ANYWHERE. {frame} Remove the reference duck entirely, including "
                    "hidden ducks, duck toys, birds, duck-shaped objects, duck pictures and reflections. "
                )
            else:
                multiple = condition == "multiple"
                if condition in {"partial", "heavy"}:
                    intention = _occlusion(placement, condition == "heavy")
                    geometry = intention.pop("geometry")
                    anchor = intention.pop("anchor")
                else:
                    pose = (
                        "Upright in a three-quarter side view, base resting on the surface.",
                        "Lying on its side with belly facing the camera, supported by the surface.",
                        "Tilted 35 degrees on a narrow ledge, supported by a small block behind it.",
                    )[index % 3]
                    intention = {
                        "occlusion_pattern": "none",
                        "pose": pose,
                        "visible_parts": "The complete unobscured primary duck.",
                        "hidden_parts": "none",
                    }
                    geometry = "Keep the primary duck wholly unobscured."
                    anchor = (
                        "Centre the primary duck."
                        if placement == "centre"
                        else f"Place visible outer contours near the {' and '.join(placement.upper().split('-'))} borders."
                    )
                    if multiple:
                        secondary = _occlusion("centre", index % 2 == 0)
                        intention["occlusion_pattern"] = (
                            "Primary clear. Secondary: " + secondary["occlusion_pattern"]
                        )
                        intention["pose"] += " Secondary: " + secondary["pose"]
                        intention["visible_parts"] += " Secondary: " + secondary["visible_parts"]
                        intention["hidden_parts"] = "Secondary only: " + secondary["hidden_parts"]
                        geometry += " For the SECONDARY duck only: " + secondary["geometry"]
                frame = (
                    f"The complete {'primary ' if multiple else ''}duck, including hidden anatomy, "
                    f"spans {SCALES[distance]} of image width. {anchor} "
                    "Every complete silhouette fits inside the frame without clipping."
                )
                if placement != "centre":
                    frame += " Visible outer contours at named borders have a 1 to 2 percent image-width margin."
                if distance == "extreme-wide":
                    frame += " Take an extreme wide establishing view; the duck is a tiny incidental object, about 31 to 46 pixels wide at 768 pixels."
                if multiple:
                    secondary_size = {
                        "extreme-close": "8 to 12 percent",
                        "close": "12 to 18 percent",
                    }.get(distance, SCALES[distance])
                    frame += f" Secondary width is {secondary_size}; put it at another depth on the opposite side with a clear gap."
                count_text = (
                    "EXACTLY TWO separate physical ducks"
                    if multiple
                    else "EXACTLY ONE physical duck"
                )
                prompt = (
                    f"{distance.upper()}, {placement.upper()}. {frame} Show {count_text} matching "
                    f"the reference yellow rubber toy. {intention['pose']} {geometry} "
                    "Keep normal connected anatomy and plausible physical support. "
                )
                truncation = "none"
            clutter_text = CLUTTER[clutter]
            if condition == "no-duck":
                clutter_text = clutter_text.replace(", keeping the stated visible parts clear", "")
            prompt += (
                f"Replace the reference background with this setting: {background} {clutter_text} "
            )
            if distractors != "none":
                prompt += f"Include separate distractors: {distractors}, without faces, bills or animal shapes. "
            prompt += "Use diffuse daylight and natural contact shadows; no added text, extra ducks or duck depictions."
            cases.append(
                {
                    **intention,
                    "id": f"val-v1-{condition}-{index + 1:03d}",
                    "seed": SEED_START + number,
                    "condition": condition,
                    "reference_index": (number % reference_count + number // reference_count)
                    % reference_count,
                    "distance": distance,
                    "placement": placement,
                    "framing": frame,
                    "truncation": truncation,
                    "background": background,
                    "clutter": clutter,
                    "distractors": distractors,
                    "prompt": prompt,
                    "intended_split": "val",
                    "suggested_capture_group": f"synthetic-validation-v1-scene-{(index * 3 + condition_index) % len(BACKGROUNDS) + 1:02d}",
                }
            )
    assert all(set(INTENTION_FIELDS) <= case.keys() for case in cases)
    return cases
