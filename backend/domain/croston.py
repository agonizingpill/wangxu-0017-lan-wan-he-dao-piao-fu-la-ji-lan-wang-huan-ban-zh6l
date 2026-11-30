"""Calculate bias-adjusted intermittent catch forecasts for one net."""


def sba(series, alpha):
    events = [(position, amount) for position, amount in enumerate(series, start=1) if amount > 0]
    if not events:
        return 0.0, 0
    previous, amount = events[0]
    interval = float(previous)
    for position, caught in events[1:]:
        amount += alpha * (caught - amount)
        interval += alpha * (position - previous - interval)
        previous = position
    return (1 - alpha / 2) * amount / interval, len(events)
