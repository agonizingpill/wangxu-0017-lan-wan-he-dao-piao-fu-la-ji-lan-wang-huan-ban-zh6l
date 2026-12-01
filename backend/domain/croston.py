"""Bias-adjusted intermittent catch forecast over arrival days.

Catch is only observed when a patrol actually reaches the net, so intervals are
measured in *arrivals* (checked checkpoints) rather than calendar days. A checked
reach that caught nothing still arrived and therefore occupies an arrival slot;
a closed reach did not arrive and is skipped.
"""


def sba(series, alpha):
    """Run Croston SBA over an arrival-indexed series of checked catches.

    ``series`` lists the catch of each checked checkpoint in date order, so a
    position is an arrival index (not a calendar-day offset). ``alpha`` may be a
    :class:`~decimal.Decimal`; it is converted to ``float`` here.

    Returns a dict with the raw daily rate, the smoothed weight and interval, and
    how many checkpoints recorded a non-zero catch.
    """
    alpha = float(alpha)
    events = [(position, amount) for position, amount in enumerate(series, start=1) if amount > 0]
    if not events:
        return {"daily_kg": 0.0, "days_with_catch": 0, "smoothed_kg": 0.0, "interval_days": 0.0}
    previous, amount = events[0]
    interval = float(previous)
    for position, caught in events[1:]:
        amount += alpha * (caught - amount)
        interval += alpha * (position - previous - interval)
        previous = position
    return {
        "daily_kg": (1 - alpha / 2) * amount / interval,
        "days_with_catch": len(events),
        "smoothed_kg": amount,
        "interval_days": interval,
    }
