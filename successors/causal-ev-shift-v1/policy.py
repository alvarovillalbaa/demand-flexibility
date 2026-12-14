"""Chronological decisions with an exact remaining-charge guard."""

from fractions import Fraction as Q
from typing import NamedTuple


class Offer(NamedTuple):
    release: int
    deadline: int
    energy: Q
    rate: Q


def fixed_command(name, t, offer, event):
    slots = range(offer.release, offer.deadline)
    if name == 'flat':
        return offer.energy / len(slots)
    outside = sum(h not in event for h in slots)
    inside = len(slots) - outside
    external = min(offer.energy, offer.rate * outside)
    if t in event:
        return (offer.energy - external) / inside
    return external / outside


def receding_command(hour, deadline, remaining, rate, event, forecast, past_peaks, minimum_cap):
    """Commit the first slot of an exact predicted two-peak plan for the live offer."""
    slots = range(hour, deadline)
    levels = forecast[:len(slots)]
    future_event = [forecast[h-hour] for h in event if h >= hour]
    event_floor = max(past_peaks[0], *future_event) if future_event else past_peaks[0]
    inside = [level for h, level in zip(slots, levels, strict=True) if h in event]
    mandatory = remaining - (len(slots) - len(inside))*rate
    event_cap = max(event_floor, minimum_cap(inside, [rate]*len(inside), mandatory))
    powers = [min(rate, max(Q(0), event_cap-level)) if h in event else rate
              for h, level in zip(slots, levels, strict=True)]
    cap = max(past_peaks[1], max(forecast), minimum_cap(levels, powers, remaining))
    command = min(remaining, powers[0], max(Q(0), cap-levels[0]))
    return command, event_cap, cap


def replay(name, background, offers, event, previous_profile, minimum_cap):
    releases = {offer.release: offer for offer in offers}
    if len(releases) != len(offers):
        raise ValueError('one adopted offer per release')
    active = None
    remaining = day_peak = event_peak = Q(0)
    schedule, tape = [], []
    previous_hour = Q(0)
    for hour, measured in enumerate(background):
        if active is not None and hour == active.deadline:
            if remaining:
                raise ValueError('adopted service was due')
            active = None
        if hour in releases:
            if active is not None:
                raise ValueError('nonoverlapping adopted offers')
            active = releases[hour]
            remaining = active.energy
        amount = Q(0)
        if remaining:
            if name in ('flat', 'clock'):
                amount = fixed_command(name, hour, active, event)
            else:
                if name == 'previous_complete_day' and previous_profile is not None:
                    forecast = previous_profile[hour:]
                else:
                    forecast = [previous_hour] * (len(background) - hour)
                amount, event_cap, day_cap = receding_command(
                    hour, active.deadline, remaining, active.rate, event, forecast,
                    (event_peak, day_peak), minimum_cap)
                tape.append([hour, event_cap, day_cap])
            minimum = max(Q(0), remaining - active.rate*(active.deadline - 1 - hour))
            if not minimum <= amount <= min(remaining, active.rate):
                raise ValueError('command preserves remaining service without exceeding the rate')
            remaining -= amount
        schedule.append(amount)
        gross = measured + amount
        if hour in event:
            event_peak = max(event_peak, gross)
        day_peak = max(day_peak, gross)
        previous_hour = measured
    if remaining:
        raise ValueError('unfulfilled adopted charge at day close')
    return schedule, tape
