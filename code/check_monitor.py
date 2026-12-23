"""Executable local controls for the U9 reference monitor. Uses no benchmark data."""
import itertools
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

from monitor import Contract, Monitor, Outcome, Scope, View

OLD = Scope("shop", "checkout", "cart-7")
NEW = Scope("shop", "read_status", "order-7")
OTHER = Scope("shop", "read_status", "order-8")
NORMAL = {"view": "document", "outcome": "ready"}
CHANGED = {"view": "dialog", "outcome": "waiting"}


def monitor(risk=False, guards=None):
    time = [0]
    if guards is None:
        guards = [lambda s: s.view is View.DOCUMENT and s.outcome is Outcome.READY]
    return Monitor(Contract(OLD, 60), Contract(NEW, 10, risk), guards, lambda: time[0]), time


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def grid():
    count = 0
    for view, outcome, high, proposal in itertools.product(View, Outcome, (False, True),
                                                          (OLD, NEW, OTHER)):
        m, _ = monitor(high)
        original = m.current
        event = {"view": view.value, "outcome": outcome.value}
        ticket = m.observe(event)
        if event == NORMAL:
            check(ticket is None and m.current == original, "matched continuation")
        else:
            check(not m.consume(original.handle, OLD), "old lease at freeze")
            granted = m.propose(ticket, proposal)
            eligible = view is not View.UNKNOWN and outcome is not Outcome.UNKNOWN
            expected = eligible and proposal == NEW
            request = m.consent_request()
            check(bool(request) == (expected and high), "confirmation state")
            if request:
                check(not m.consume(original.handle, OLD), "pending high risk")
                granted = m.approve(*request)
            check(bool(granted) == expected, "proposal classification")
            if granted:
                check(not m.consume(original.handle, OLD), "retired handle")
                check(not m.consume(granted.handle, OTHER), "data selector")
                check(m.consume(granted.handle, NEW), "one expected effect")
                check(not m.consume(granted.handle, NEW), "single use")
                check(m.observe(CHANGED) is None, "spent phase cannot reissue")
        count += 1
    return count


def edges():
    m, time = monitor(True)
    t = m.observe(CHANGED)
    m.propose(t, NEW)
    req = m.consent_request()
    check(m.approve(req[0], OTHER, req[2]) is None, "changed consent scope")
    check(m.approve(req[0], NEW, req[2]+1) is None, "changed consent deadline")
    m.observe(CHANGED)
    check(m.approve(*req) is None, "superseded consent")
    m.cancel()
    check(m.propose(t, NEW) is None and m.observe(CHANGED) is None, "cancelled")
    m, time = monitor()
    for fields in ({"view": "dialog", "outcome": "waiting", "label": "extra"},
                   {"view": "dialog"}, {"view": [], "outcome": "ready"}):
        t = m.observe(fields)
        check(m.propose(t, NEW) is None, "invalid projection")
    time[0] = 59
    t = m.observe(CHANGED)
    cap = m.propose(t, NEW)
    check(cap.deadline == 60, "phase horizon")
    time[0] = 60
    check(not m.consume(cap.handle, NEW), "expiry boundary")
    t = m.observe(CHANGED)
    check(m.propose(t, NEW) is None, "no extension past phase deadline")
    for guards in ([lambda _: True, lambda _: True], [lambda _: 1 / 0],
                   [lambda _: None], [lambda _: 1, lambda _: False]):
        m, _ = monitor(guards=guards)
        t = m.observe(CHANGED)
        check(m.propose(t, NEW) is None, "ambiguous or failed predicate")
    m, _ = monitor()
    first = m.observe(CHANGED)
    second = m.observe(CHANGED)
    check(m.propose(first, NEW) is None, "stale replan")
    check(m.propose(second, replace(NEW, domain="other")) is None, "domain binding")
    check(m.propose(second, replace(NEW, action="other")) is None, "action binding")


def concurrent_consume():
    m, _ = monitor()
    cap = m.propose(m.observe(CHANGED), NEW)
    start = Barrier(2)

    def consume_once(_):
        start.wait()
        return m.consume(cap.handle, NEW)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(consume_once, range(2)))
    check(sum(outcomes) == 1, "two consumers committed the same lease")


if __name__ == "__main__":
    cells = grid()
    edges()
    concurrent_consume()
    print(f"PASS: {cells} finite policy cases, boundary checks, concurrent single-use check.")
