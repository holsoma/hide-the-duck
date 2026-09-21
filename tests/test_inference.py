import pytest

from hide_duck.inference import BoundingBox, Prediction, Timing


def test_prediction_serialises_contract() -> None:
    prediction = Prediction(
        model="detector",
        version="v0",
        image_width=640,
        image_height=480,
        boxes=[BoundingBox(1, 2, 30, 40, "duck", 0.75)],
        timing=Timing(1.0, 2.0, 0.5),
    )
    assert prediction.as_dict()["boxes"][0]["label"] == "duck"


def test_bounding_box_rejects_invalid_confidence() -> None:
    with pytest.raises(ValueError, match="Confidence"):
        BoundingBox(1, 2, 30, 40, "duck", 1.1)
