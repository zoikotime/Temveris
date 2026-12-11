"""This employee's expected hours, summed over the days they are scheduled.

Moved out of the input-based risk engine when that engine was removed
(scope X4). /reports/workload is the caller.
"""
import logging

_log = logging.getLogger("temveris.expected_hours")


# Last-resort value if the canonical resolver itself fails. NOT a policy: the
# policy is `schedule.expected_work_hours`, resolved per employee below. This
# exists only so a resolver outage degrades to a number instead of a crash, and
# it is logged when it is used.
_FALLBACK_EXPECTED_HOURS = 8.0


def _expected_hours_per_day(db, user) -> float:
    """Required hours per day for this employee, from the canonical resolver.

    Never raises — a resolver problem must not break the intelligence rollup.
    """
    try:
        from app import _tz as _tzmod
        from app.attendance_policy import resolve_expected_work_seconds
        org_id = getattr(user, "organization_id", None)
        secs = resolve_expected_work_seconds(
            db, user, _tzmod.local_date(db, org_id))
        if secs and secs > 0:
            return secs / 3600.0
    except Exception:
        _log.warning("expected-hours resolve failed user=%s; using the "
                        "fallback of %sh", getattr(user, "id", None),
                        _FALLBACK_EXPECTED_HOURS, exc_info=True)
    return _FALLBACK_EXPECTED_HOURS


def _expected_seconds_over(db, user, start_date, end_date,
                           sched_by_date=None) -> int:
    """This employee's obligation across [start_date, end_date] INCLUSIVE.

    Sums the daily requirement over the days the resolver says they actually
    work, so a Mon-Fri employee is not measured against a seven-day week and a
    Mon-Sat one is not measured against a five-day week. Falls back to the
    per-day figure times the calendar span only if the resolver is unavailable,
    which is the previous behaviour and is never silently preferred.

    ``sched_by_date`` — ``{date: EffectiveSchedule}`` ALREADY resolved for this
    user by a caller that batched the whole cohort. Optional, and omitting it
    keeps the original behaviour exactly; this mirrors the optional ``ctx``
    argument ``resolve_work_schedule`` already takes.

    It exists because ``resolve_work_schedules_over(db, [user], days)`` builds
    its prefetch context per CALL, so a report looping over employees paid for a
    whole build_context each time: /reports/workload measured 692 statements and
    ~98 s for 57 employees. Passing a pre-resolved map collapses that to one
    prefetch for the report. The summing rule stays here, in one place — a
    caller that re-implemented it could silently disagree with the other reports.
    """
    try:
        from datetime import timedelta as _td
        days = []
        d = start_date
        while d <= end_date:
            days.append(d)
            d += _td(days=1)
        if not days:
            return 0
        if sched_by_date is None:
            from app.schedule_policy.resolver import resolve_work_schedules_over
            by_date = resolve_work_schedules_over(db, [user], days)
            sched_by_date = {d: (by_date.get(d) or {}).get(user.id) for d in days}
        total = 0
        for d in days:
            sched = sched_by_date.get(d)
            if sched is not None and sched.is_working_day:
                total += int(sched.expected_work_seconds or 0)
        return total
    except Exception:
        _log.warning("expected-seconds-over resolve failed user=%s",
                        getattr(user, "id", None), exc_info=True)
        span = max(1, (end_date - start_date).days + 1)
        return int(_expected_hours_per_day(db, user) * 3600 * span)
