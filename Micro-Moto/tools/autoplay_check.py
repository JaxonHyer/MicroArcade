"""Autopilot playability check: can a simple bot finish each Micro Moto level?"""
import math
import os
import sys

GAME = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                    "MicroArcade", "Micro-Moto")
sys.path.insert(0, GAME)

from moto_engine import MotoGame
from levels import LEVEL_COUNT, ground_at, slope_at, saw_y

BRAKE_DECEL = 340.0
THROTTLE_ACC = 210.0


def _nearest_saw(game, p):
    """Nearest saw ahead with clear ground (no gap) between bike and blade."""
    lvl = game.level
    best = None
    for h in lvl["hazards"]:
        if h["t"] != "saw":
            continue
        dist = h["x"] - p["x"]
        if dist < -20.0 or dist > 140.0:
            continue
        if any(g0 < h["x"] and g1 > p["x"] for g0, g1 in lvl["gaps"]):
            continue  # never brake for a saw across a pit
        if best is None or dist < best[0]:
            best = (dist, h)
    return best


def _blade_at(h, clock):
    mid = 0.5 * (h["y0"] + h["y1"])
    amp = 0.5 * (h["y1"] - h["y0"])
    return mid + amp * math.sin(clock * h["sp"])


def _blade_zone(lvl, h):
    """(low, high) blade y band that would collide while passing."""
    gh = ground_at(lvl, h["x"])
    ride = (gh if gh is not None else 100.0) - 7.0
    return (ride - 11.0, ride + 11.0)


def _time_to_cover(v0, s, a):
    """Time to cover distance s from speed v0 under acceleration a."""
    if s <= 0.0:
        return 0.0
    disc = v0 * v0 + 2.0 * a * s
    if disc < 0.0:
        return 1e9
    return (-v0 + math.sqrt(disc)) / a


def _cross_danger(game, p, dist, h):
    """True if the blade sweeps through the pass zone while we cross it.

    Only the time spent inside |dx| <= ~10px matters — the approach itself
    is safe no matter what the blade does.
    """
    lvl = game.level
    lo, hi = _blade_zone(lvl, h)
    v0 = max(p["vx"], 0.0)
    t_in = _time_to_cover(v0, max(0.0, dist - 10.0), THROTTLE_ACC)
    t_out = _time_to_cover(v0, dist + 10.0, THROTTLE_ACC) + 0.05
    n = max(3, int((t_out - t_in) / 0.03) + 1)
    for k in range(n + 1):
        b = _blade_at(h, game.clock + t_in + (t_out - t_in) * k / n)
        if lo < b < hi:
            return True
    return False


def _saw_eval(game, p, dist, h):
    """One-shot decision: 'brake', 'cross', or 'wait'."""
    if dist < 12.0:
        return "cross"  # already committed
    danger = _cross_danger(game, p, dist, h)
    if not danger:
        return "cross"
    if p["vx"] > 6.0:
        d_stop = p["vx"] * p["vx"] / (2.0 * BRAKE_DECEL)
        if p["x"] + d_stop < h["x"] - 18.0:
            return "brake"
        return "cross"  # too late to stop; commit
    return "wait"


def _saw_action(game, p, state):
    """Sticky saw state machine -> (action, new_state).

    state: None | ('brake'|'wait'|'cross', saw_x). Sticky so the bot never
    oscillates brake/go while a blade swings.
    """
    if state is not None:
        kind, sx = state
        if p["x"] > sx + 15.0:
            state = None  # cleared the saw
        elif kind == "brake":
            if p["vx"] > 5.0:
                return "brake", state
            state = ("wait", sx)
        elif kind == "wait":
            found = _nearest_saw(game, p)
            if found is None:
                state = None
            else:
                dist, h = found
                if _saw_eval(game, p, dist, h) == "cross":
                    state = ("cross", sx)
                else:
                    return ("brake" if p["vx"] > 2.0 else "hold"), state
        elif kind == "cross":
            # Self-correct a bad early commit while there's still room.
            found = _nearest_saw(game, p)
            if found is not None:
                dist, h = found
                if dist > 25.0 and p["vx"] > 20.0:
                    if _saw_eval(game, p, dist, h) == "brake":
                        return "brake", ("brake", sx)
            if state is not None and state[0] == "cross":
                return "go", state

    found = _nearest_saw(game, p)
    if found is None:
        return "go", state
    dist, h = found
    if not p["grounded"]:
        return "go", state  # finish the jump first
    decision = _saw_eval(game, p, dist, h)
    if decision == "brake":
        return "brake", ("brake", h["x"])
    if decision == "wait":
        return ("brake" if p["vx"] > 2.0 else "hold"), ("wait", h["x"])
    return "go", ("cross", h["x"])


def play_level(idx, max_frames=60 * 60):
    game = MotoGame()
    game.start_level(idx)
    p = game.player
    frames = 0
    crashes = 0
    max_x = 0.0
    saw_state = None
    while frames < max_frames:
        frames += 1
        action, saw_state = _saw_action(game, p, saw_state)
        inp = {"up": action == "go"}
        if action in ("brake", "hold") and abs(p["vx"]) > 1.0:
            inp["down"] = True
        if p["grounded"]:
            # Preemptive lean for upcoming terrain.
            s_ahead = slope_at(game.level, p["x"] + 26)
            if s_ahead is not None and s_ahead < -0.45 and p["vx"] > 60:
                inp["left"] = True   # nose up for the ramp
            s_here = slope_at(game.level, p["x"])
            if s_here is not None and s_here > 0.55:
                inp["right"] = True  # nose down with the drop
        else:
            # Airborne: level out toward the local slope.
            target = 0.0
            s_now = slope_at(game.level, p["x"])
            if s_now is not None:
                target = math.atan(s_now)
            diff = p["angle"] - target
            if diff > 0.18:
                inp["left"] = True
            elif diff < -0.18:
                inp["right"] = True
        game.step(1.0 / 60.0, inp)
        max_x = max(max_x, p["x"])
        if game.state == "complete":
            return ("FINISH", frames, crashes, max_x, game.final_time)
        if game.state == "crashed":
            crashes += 1
            saw_state = None  # restart resets position; drop sticky state
            if crashes > 8:
                return ("STUCK", frames, crashes, max_x, 0.0)
    return ("TIMEOUT", frames, crashes, max_x, 0.0)


def main():
    ok = 0
    for i in range(LEVEL_COUNT):
        result = play_level(i)
        status, frames, crashes, max_x, t = result
        lvl_name = __import__("levels").get_level(i)["name"]
        mark = "OK " if status == "FINISH" else "FAIL"
        if status == "FINISH":
            ok += 1
        print("%s L%-2d %-13s %-8s frames=%-4d crashes=%-2d max_x=%.0f time=%.1f"
              % (mark, i + 1, lvl_name, status, frames, crashes, max_x, t))
    print("\n%d/%d levels completable by autopilot" % (ok, LEVEL_COUNT))
    return 0 if ok == LEVEL_COUNT else 1


if __name__ == "__main__":
    sys.exit(main())
