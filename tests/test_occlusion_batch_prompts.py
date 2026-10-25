"""Check the full pool's intended coverage without claiming generated-image quality."""

import re
from collections import Counter

import pytest

from hide_duck.generation import occlusion_batch as prompts


@pytest.fixture
def cases():
    return prompts.build_cases()


def test_one_reproducible_pool_has_exact_condition_counts_and_unique_generation_ids(cases):
    assert cases == prompts.build_cases()
    assert len(cases) == 150
    assert Counter(case["condition"] for case in cases) == {
        "partial": 45,
        "heavy": 45,
        "multiple": 30,
        "no-duck": 15,
        "ordinary": 15,
    }
    assert len({case["id"] for case in cases}) == 150
    assert all(
        re.fullmatch(r"v6-(partial|heavy|multiple|no-duck|ordinary)-\d{3}", case["id"])
        for case in cases
    )
    assert [case["seed"] for case in cases] == list(range(700001, 700151))
    assert prompts.PROMPT_REVISION == "occlusion-v6"


def test_intentions_are_complete_strings_and_retained_in_every_candidate(cases):
    for case in cases:
        assert all(
            isinstance(case[field], str) and case[field].strip()
            for field in prompts.INTENTION_FIELDS
        )
        assert case["prompt"].strip()
        assert case["background"] in case["prompt"]
        assert case["framing"] in case["prompt"]


@pytest.mark.parametrize(
    "condition,count", [("partial", 45), ("heavy", 45), ("multiple", 30), ("ordinary", 15)]
)
def test_each_positive_condition_contains_all_five_scales_and_every_placement(
    cases, condition, count
):
    selected = [case for case in cases if case["condition"] == condition]
    assert Counter(case["distance"] for case in selected) == {
        "extreme-close": count // 5,
        "close": count // 5,
        "medium": count // 5,
        "wide": count // 5,
        "extreme-wide": count // 5,
    }
    assert {case["placement"] for case in selected} == {
        "centre",
        "left",
        "right",
        "top",
        "bottom",
        "top-left",
        "top-right",
        "bottom-left",
        "bottom-right",
    }
    for distance in prompts.SCALES:
        at_distance = [case for case in selected if case["distance"] == distance]
        assert {case["clutter"] for case in at_distance} == {"low", "moderate", "high"}
        assert {case["distractors"] == "none" for case in at_distance} == {True, False}


@pytest.mark.parametrize("condition", ["partial", "heavy"])
def test_each_occlusion_geometry_is_requested_at_every_scale(cases, condition):
    selected = [case for case in cases if case["condition"] == condition]
    assert Counter((case["placement"], case["distance"]) for case in selected) == {
        (placement, distance): 1 for placement in prompts.PLACEMENTS for distance in prompts.SCALES
    }
    assert len({case["background"] for case in selected}) == 12
    assert any(
        "whole head" in case["hidden_parts"].lower()
        or "entire head" in case["hidden_parts"].lower()
        for case in selected
    )
    assert any("belly" in case["visible_parts"] for case in selected)
    assert any("tail" in case["visible_parts"] for case in selected)
    assert any("150 degrees" in case["pose"] for case in selected)
    assert any("wedged" in case["pose"] for case in selected)


def test_reference_identity_is_balanced_without_being_locked_to_a_scale_or_condition(cases):
    assert Counter(case["reference_index"] for case in cases) == dict.fromkeys(range(10), 15)
    for reference_index in range(10):
        selected = [case for case in cases if case["reference_index"] == reference_index]
        assert {case["condition"] for case in selected} == set(prompts.CANDIDATE_COUNTS)
        counts = Counter(case["distance"] for case in selected if case["condition"] != "no-duck")
        assert set(counts) == set(prompts.SCALES)
        assert min(counts.values()) >= 2
        assert {case["distractors"] == "none" for case in selected} == {True, False}


def test_occlusion_severity_preserves_project_partial_visible_area_definition(cases):
    for case in cases:
        if case["condition"] == "partial":
            assert "conceal approximately 40 to 50 percent of its projected area" in case["prompt"]
        elif case["condition"] == "heavy":
            assert "conceal approximately 70 to 85 percent of its projected area" in case["prompt"]


def test_border_cases_keep_hidden_anatomy_in_frame_and_extreme_sizes_explicit(cases):
    for case in cases:
        if case["condition"] == "no-duck":
            continue
        assert case["truncation"] == "none"
        assert "would fit inside the frame if all occluders were removed" in case["framing"]
        if case["placement"] != "centre":
            assert "1 to 2 percent" in case["framing"]
        if case["distance"] == "extreme-wide":
            assert "4 to 6 percent" in case["framing"]
            assert "31 to 46 pixels" in case["framing"]
            assert "tiny incidental object" in case["framing"]
        if case["distance"] == "extreme-close":
            assert "70 to 85 percent" in case["framing"]
    for corner, direction in (("top-left", "down and right"), ("top-right", "down and left")):
        selected = [
            case for case in cases if case["condition"] == "heavy" and case["placement"] == corner
        ]
        assert all(
            "outer crown" in case["framing"] and direction in case["framing"] for case in selected
        )


def test_multiple_close_views_leave_space_for_a_smaller_second_duck(cases):
    selected = [case for case in cases if case["condition"] == "multiple"]
    for case in selected:
        assert "EXACTLY TWO separate physical yellow rubber ducks" in case["prompt"]
        assert "gap" in case["framing"]
        assert "SECONDARY duck only" in case["prompt"]
        assert "Secondary only:" in case["hidden_parts"]
        if case["distance"] == "extreme-close":
            assert "secondary duck spans 8 to 12 percent" in case["framing"]
        elif case["distance"] == "close":
            assert "secondary duck spans 12 to 18 percent" in case["framing"]


def test_negatives_remove_the_reference_duck_without_positive_geometry_or_scale(cases):
    selected = [case for case in cases if case["condition"] == "no-duck"]
    assert len(selected) == 15
    assert {case["framing"].split()[1] for case in selected} == {"close", "medium", "wide"}
    for case in selected:
        assert case["distance"] == "not-applicable"
        assert case["placement"] == "not-applicable"
        assert case["visible_parts"] == case["hidden_parts"] == "none"
        assert case["distractors"] != "none"
        assert "remove every duck completely" in case["prompt"]
        assert "Replace the reference background entirely" in case["prompt"]
        assert "percent" not in case["prompt"]
        assert "EXACTLY ONE" not in case["prompt"]
        assert "EXACTLY TWO" not in case["prompt"]
        assert "visible duck fragments" not in case["prompt"]


@pytest.mark.parametrize("count", [0, -1, True, 2.5, "10", None])
def test_invalid_reference_counts_fail_before_planning(count):
    with pytest.raises(ValueError, match="positive integer"):
        prompts.build_cases(count)
