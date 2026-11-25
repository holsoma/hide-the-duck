"""CPU regression tests against the pinned detector's real assigner and loss."""

from types import SimpleNamespace

import pytest
import torch
from fragment_loss import FragmentLoss
from torch import nn
from ultralytics.utils.loss import v8DetectionLoss


def detector():
    model = nn.Linear(1, 1)
    model.args = SimpleNamespace(box=7.5, cls=0.5, dfl=1.5)
    # Exercise negative class entries at foreground anchors as well as background anchors.
    model.model = [SimpleNamespace(nc=2, reg_max=8, stride=torch.tensor([4.0]))]
    return model


def compute(criterion, empty):
    # At a 160 px input, the 12 × 12 first label lies exactly at the threshold.
    batch = {
        "img": torch.zeros(1, 3, 160, 160),
        "batch_idx": torch.tensor([] if empty else [0.0, 0.0]),
        "cls": torch.empty(0, 1) if empty else torch.tensor([[1.0], [0.0]]),
        "bboxes": torch.tensor([[0.25, 0.25, 12 / 160, 12 / 160], [0.75, 0.75, 0.35, 0.35]]),
    }
    if empty:
        batch["bboxes"] = torch.empty(0, 4)
    generator = torch.Generator().manual_seed(1729)
    boxes = torch.randn(1, 32, 40 * 40, generator=generator, requires_grad=True)
    scores = torch.randn(1, 2, 40 * 40, generator=generator, requires_grad=True)
    preds = {"boxes": boxes, "scores": scores, "feats": [torch.zeros(1, 1, 40, 40)]}
    assigned = []

    def capture(_module, _inputs, output):
        assigned.extend(output)

    with criterion.assigner.register_forward_hook(capture):
        loss, detached = criterion(preds, batch)
    gradients = torch.autograd.grad(loss.sum(), (boxes, scores))
    assert torch.equal(torch.stack(list(detached.values())), loss.detach())
    return loss, gradients, assigned


@pytest.mark.parametrize("empty", [False, True])
def test_multiplier_one_is_stock(empty):
    model = detector()
    base, grads, _ = compute(v8DetectionLoss(model), empty)
    observed, new_grads, _ = compute(FragmentLoss(model, 1), empty)
    assert torch.equal(observed, base)
    assert all(torch.equal(a, b) for a, b in zip(grads, new_grads, strict=True))


@pytest.mark.parametrize("empty", [False, True])
def test_only_small_positive_class_gradients_change(empty):
    model = detector()
    base, (box_grad, score_grad), before = compute(v8DetectionLoss(model), empty)
    criterion = FragmentLoss(model, 2)
    weighted, (new_box_grad, new_score_grad), after = compute(criterion, empty)
    assert all(torch.equal(a, b) for a, b in zip(before, after, strict=True))
    assert torch.equal(weighted[[0, 2]], base[[0, 2]])
    assert torch.equal(box_grad, new_box_grad)

    # The small duck has class 1; the larger duck has class 0.
    positive = before[2].transpose(1, 2) > 0
    selected = positive.clone()
    selected[:, 0, :] = False
    if empty:
        assert torch.equal(base, weighted)
        assert not selected.any()
    else:
        assert selected.any() and positive[:, 0, :].any()
        assert weighted[1] > base[1]
        assert torch.count_nonzero(score_grad[selected]) > 0
    assert criterion.weighted_terms.item() == selected.sum().item()
    assert criterion.positive_terms.item() == positive.sum().item()
    assert torch.equal(new_score_grad[~selected], score_grad[~selected])
    assert torch.equal(new_score_grad[selected], 2 * score_grad[selected])
