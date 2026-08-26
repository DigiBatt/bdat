"""Tests for UniformCycling's pause-duration match tolerance.

Regression: a rest pause programmed as a fixed wall-clock timer (e.g. a
cycler step "PAUO 1 min") is logged with a couple of seconds of real
equipment jitter around its ~60s setpoint. UniformCycling's default
pause-duration tolerance (2% relative, no absolute slack) is tight enough
that this jitter alone can make RepeatSteps reject an otherwise-uniform
repeat, so real aging cycles fall through to whatever other pattern (e.g.
Captest) also matches a single cycle.
"""

from bdat.entities.cadi_templates.batteryspecies import BatterySpecies
from bdat.entities.steps.step import CCStep, Pause
from bdat.resources.patterns.uniform_cycling import UniformCycling

_SPECIES = BatterySpecies(title="test", capacity=3.2)


def _cc(step_id: int, start: float, duration: float, current: float) -> CCStep:
    charge = current * duration / 3600.0
    return CCStep(
        stepId=step_id,
        start=start,
        end=start + duration,
        rowStart=step_id * 10,
        rowEnd=step_id * 10 + 10,
        duration=duration,
        charge=charge,
        startTime=None,
        endTime=None,
        current=current,
        voltageStart=3.0,
        voltageEnd=4.2 if current > 0 else 2.5,
    )


def _pause(step_id: int, start: float, duration: float) -> Pause:
    return Pause(
        stepId=step_id,
        start=start,
        end=start + duration,
        rowStart=step_id * 10,
        rowEnd=step_id * 10 + 10,
        duration=duration,
        charge=0.0,
        startTime=None,
        endTime=None,
        voltageStart=3.0,
        voltageEnd=3.0,
    )


def _make_cycles(pause_durations: list[float]) -> list:
    """One charge/pause/discharge cycle per entry in *pause_durations*."""
    steps = []
    t = 0.0
    for duration in pause_durations:
        steps.append(_cc(len(steps), t, 3600.0, 1.6))
        t += 3600.0
        steps.append(_pause(len(steps), t, duration))
        t += duration
        steps.append(_cc(len(steps), t, 3600.0, -1.6))
        t += 3600.0
    return steps


def test_default_tolerance_rejects_jittery_fixed_pause():
    """A ~60s timer logged as 59.0s then 57.0s (3.4% apart) fails to repeat
    under the default 2%-relative/0-absolute duration tolerance."""
    steps = _make_cycles([59.0, 57.0])
    match = UniformCycling().pattern(_SPECIES).match_at_position(steps, 0)

    assert match is None


def test_absolute_tolerance_recovers_jittery_fixed_pause():
    """The same data matches once a few seconds of absolute slack is
    configured, since the pause's nominal duration never actually changes."""
    steps = _make_cycles([59.0, 57.0])
    pattern = UniformCycling(pauseDurationTolerance=(0.02, 5.0)).pattern(_SPECIES)
    match = pattern.match_at_position(steps, 0)

    assert match is not None
    assert len(match.subMatches) == 2


def test_absolute_tolerance_still_rejects_genuinely_different_pause():
    """Loosening the pause tolerance must not make it match a pause that is
    actually a different length by design (e.g. a longer scheduled rest)."""
    steps = _make_cycles([60.0, 600.0])
    pattern = UniformCycling(pauseDurationTolerance=(0.02, 5.0)).pattern(_SPECIES)
    match = pattern.match_at_position(steps, 0)

    assert match is None


def test_default_tolerance_unchanged_for_uniform_pauses():
    """Existing behaviour (no configuration) is untouched for pauses that
    already match tightly."""
    steps = _make_cycles([60.0, 60.02, 59.99])
    match = UniformCycling().pattern(_SPECIES).match_at_position(steps, 0)

    assert match is not None
    assert len(match.subMatches) == 3
