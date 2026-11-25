"""Weight small visible duck boxes during detector training with Ultralytics 8.4.157."""

import math

import torch
from ultralytics.utils.loss import v8DetectionLoss
from ultralytics.utils.torch_utils import unwrap_model

REFERENCE_AREA_FRACTION = 2304 / 640**2


class FragmentLoss(v8DetectionLoss):
    """Scale the whole BCE term for a small foreground anchor's positive class.

    The target is the visible-extent label after augmentation and letterboxing.
    A label is small if its area is at most 2,304 pixels at a nominal 640 × 640
    input, or the same fraction of an input of another size. The score remains
    the assigner's original soft target. Background classes and anchors keep
    their original weights, including assigned anchors with a zero soft target.
    """

    def __init__(self, model, multiplier):
        super().__init__(model)
        if not math.isfinite(multiplier) or multiplier < 1:
            raise ValueError("The small-box multiplier must be finite and at least one.")
        self.multiplier = multiplier
        self.weighted_terms = torch.zeros((), device=self.device, dtype=torch.int64)
        self.positive_terms = torch.zeros_like(self.weighted_terms)

    def get_assigned_targets_and_loss(self, preds, batch):
        if self.multiplier == 1:
            return super().get_assigned_targets_and_loss(preds, batch)

        height, width = batch["img"].shape[-2:]
        area_limit = height * width * REFERENCE_AREA_FRACTION
        small_foreground = None

        def read_assignment(_module, _inputs, assigned):
            nonlocal small_foreground
            _, boxes, _, foreground, _ = assigned
            extents = boxes[..., 2:] - boxes[..., :2]
            small_foreground = foreground.bool() & (extents.prod(dim=-1) <= area_limit)

        def weight_positive_bce(_module, inputs, bce):
            if small_foreground is None:
                raise RuntimeError("BCE ran before task-aligned assignment.")
            _, targets = inputs
            positive = targets > 0
            selected = small_foreground.unsqueeze(-1) & positive
            self.positive_terms += positive.sum()
            self.weighted_terms += selected.sum()
            return torch.where(selected, bce * self.multiplier, bce)

        # Both hooks last one stock loss invocation, including cleanup on error.
        # No changes to assignment outputs, normalisation, or box/DFL loss.
        with (
            self.assigner.register_forward_hook(read_assignment),
            self.bce.register_forward_hook(weight_positive_bce),
        ):
            return super().get_assigned_targets_and_loss(preds, batch)


def install_fragment_loss(trainer, multiplier=2.0):
    """Attach at on_train_start, after the trainer creates its inference EMA."""
    model = unwrap_model(trainer.model)
    if type(model.init_criterion()) is not v8DetectionLoss:
        raise ValueError("This experiment requires the standard YOLO detection criterion.")
    model.criterion = FragmentLoss(model, multiplier)
    return model.criterion
