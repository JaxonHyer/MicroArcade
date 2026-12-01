# Authentic 1982 Namco-inspired Round Layouts & Difficulty Progression for Dig-Dug
# Grid: 16 columns (0..15) x 14 underground rows (0..13)
# Dig Dug spawns in center pocket: vertical shaft (col 7, rows 0..6) + pocket (cols 7..8, row 6)

# Each tunnel spec is (c1, r1, c2, r2) inclusive along a straight horizontal or vertical line.
# Each enemy spec is (kind, col, row, initial_dir) where dir: 0=RIGHT, 1=DOWN, 2=LEFT, 3=UP.
# Each rock spec is (col, row) embedded in solid dirt with solid dirt directly beneath (col, row+1).

ROUND_LAYOUTS = (
    # Round 1: Classic 3-chamber opener (2 Pookas, 1 Fygar, 3 Rocks)
    {
        "tunnels": (
            (2, 2, 5, 2),     # Top-left horizontal Pooka chamber
            (12, 2, 12, 5),   # Top-right vertical Pooka chamber
            (9, 10, 13, 10),  # Bottom-right horizontal Fygar chamber
        ),
        "enemies": (
            ("pooka", 3, 2, 0),
            ("pooka", 12, 3, 1),
            ("fygar", 11, 10, 2),
        ),
        "rocks": (
            (3, 5),
            (10, 3),
            (5, 9),
        ),
    },
    # Round 2: 4 enemies (2 Pookas, 2 Fygars, 4 Rocks)
    {
        "tunnels": (
            (1, 2, 4, 2),
            (11, 2, 14, 2),
            (2, 9, 2, 12),
            (10, 10, 13, 10),
        ),
        "enemies": (
            ("pooka", 2, 2, 0),
            ("fygar", 12, 2, 2),
            ("pooka", 2, 10, 1),
            ("fygar", 11, 10, 0),
        ),
        "rocks": (
            (4, 4),
            (11, 4),
            (5, 8),
            (13, 7),
        ),
    },
    # Round 3: 5 enemies (3 Pookas, 2 Fygars, 4 Rocks)
    {
        "tunnels": (
            (2, 1, 5, 1),
            (13, 2, 13, 5),
            (1, 6, 4, 6),
            (3, 11, 6, 11),
            (10, 11, 14, 11),
        ),
        "enemies": (
            ("pooka", 3, 1, 0),
            ("pooka", 13, 3, 1),
            ("fygar", 2, 6, 0),
            ("pooka", 4, 11, 0),
            ("fygar", 12, 11, 2),
        ),
        "rocks": (
            (3, 3),
            (10, 2),
            (5, 8),
            (11, 7),
        ),
    },
    # Round 4: 5 enemies (2 Pookas, 3 Fygars, 4 Rocks)
    {
        "tunnels": (
            (1, 3, 4, 3),
            (10, 2, 14, 2),
            (2, 8, 5, 8),
            (12, 6, 12, 9),
            (8, 12, 12, 12),
        ),
        "enemies": (
            ("fygar", 2, 3, 0),
            ("pooka", 12, 2, 2),
            ("fygar", 3, 8, 0),
            ("pooka", 12, 7, 1),
            ("fygar", 10, 12, 2),
        ),
        "rocks": (
            (5, 1),
            (9, 4),
            (3, 5),
            (10, 9),
        ),
    },
    # Round 5: Desert strata debut - 6 enemies (3 Pookas, 3 Fygars, 4 Rocks)
    {
        "tunnels": (
            (2, 2, 2, 5),
            (10, 1, 13, 1),
            (11, 5, 14, 5),
            (1, 9, 4, 9),
            (5, 12, 9, 12),
            (13, 9, 13, 12),
        ),
        "enemies": (
            ("pooka", 2, 3, 1),
            ("fygar", 11, 1, 0),
            ("pooka", 12, 5, 2),
            ("fygar", 2, 9, 0),
            ("fygar", 7, 12, 2),
            ("pooka", 13, 10, 1),
        ),
        "rocks": (
            (4, 2),
            (10, 3),
            (4, 6),
            (10, 8),
        ),
    },
    # Round 6: 6 enemies (3 Pookas, 3 Fygars, 5 Rocks)
    {
        "tunnels": (
            (1, 2, 4, 2),
            (11, 2, 14, 2),
            (3, 6, 3, 9),
            (10, 7, 13, 7),
            (2, 12, 5, 12),
            (10, 11, 14, 11),
        ),
        "enemies": (
            ("fygar", 2, 2, 0),
            ("fygar", 12, 2, 2),
            ("pooka", 3, 7, 1),
            ("pooka", 11, 7, 0),
            ("pooka", 3, 12, 0),
            ("fygar", 12, 11, 2),
        ),
        "rocks": (
            (5, 3),
            (9, 2),
            (1, 5),
            (14, 4),
            (7, 9),
        ),
    },
    # Round 7: 7 enemies (4 Pookas, 3 Fygars, 5 Rocks)
    {
        "tunnels": (
            (1, 1, 4, 1),
            (11, 1, 14, 1),
            (2, 5, 5, 5),
            (11, 5, 14, 5),
            (1, 9, 1, 12),
            (5, 11, 8, 11),
            (11, 11, 14, 11),
        ),
        "enemies": (
            ("pooka", 2, 1, 0),
            ("pooka", 12, 1, 2),
            ("fygar", 3, 5, 0),
            ("fygar", 12, 5, 2),
            ("pooka", 1, 10, 1),
            ("pooka", 6, 11, 0),
            ("fygar", 12, 11, 2),
        ),
        "rocks": (
            (3, 3),
            (12, 3),
            (4, 7),
            (10, 7),
            (9, 9),
        ),
    },
    # Round 8: 7 enemies (3 Pookas, 4 Fygars, 5 Rocks)
    {
        "tunnels": (
            (2, 2, 5, 2),
            (10, 2, 13, 2),
            (2, 6, 2, 9),
            (13, 6, 13, 9),
            (4, 10, 7, 10),
            (9, 10, 11, 10),
            (6, 13, 10, 13),
        ),
        "enemies": (
            ("fygar", 3, 2, 0),
            ("fygar", 11, 2, 2),
            ("pooka", 2, 7, 1),
            ("pooka", 13, 7, 1),
            ("fygar", 5, 10, 0),
            ("pooka", 10, 10, 2),
            ("fygar", 8, 13, 0),
        ),
        "rocks": (
            (4, 4),
            (11, 4),
            (5, 7),
            (10, 7),
            (2, 11),
        ),
    },
    # Round 9: Crimson strata debut - 7 enemies (3 Pookas, 4 Fygars, 5 Rocks)
    {
        "tunnels": (
            (1, 2, 4, 2),
            (11, 2, 14, 2),
            (2, 6, 5, 6),
            (10, 6, 13, 6),
            (1, 10, 4, 10),
            (11, 10, 14, 10),
            (6, 12, 9, 12),
        ),
        "enemies": (
            ("pooka", 2, 2, 0),
            ("fygar", 12, 2, 2),
            ("fygar", 3, 6, 0),
            ("pooka", 11, 6, 2),
            ("fygar", 2, 10, 0),
            ("fygar", 12, 10, 2),
            ("pooka", 7, 12, 0),
        ),
        "rocks": (
            (3, 4),
            (12, 4),
            (4, 8),
            (11, 8),
            (7, 9),
        ),
    },
    # Round 10: Full 8 enemies (4 Pookas, 4 Fygars, 5 Rocks)
    {
        "tunnels": (
            (1, 1, 4, 1),
            (11, 1, 14, 1),
            (1, 5, 4, 5),
            (11, 5, 14, 5),
            (2, 9, 5, 9),
            (10, 9, 13, 9),
            (1, 12, 4, 12),
            (11, 12, 14, 12),
        ),
        "enemies": (
            ("pooka", 2, 1, 0),
            ("fygar", 12, 1, 2),
            ("fygar", 2, 5, 0),
            ("pooka", 12, 5, 2),
            ("pooka", 3, 9, 0),
            ("fygar", 11, 9, 2),
            ("fygar", 2, 12, 0),
            ("pooka", 12, 12, 2),
        ),
        "rocks": (
            (3, 3),
            (12, 3),
            (4, 7),
            (11, 7),
            (7, 9),
        ),
    },
    # Round 11: 8 enemies (4 Pookas, 4 Fygars, 5 Rocks - vertical shafts)
    {
        "tunnels": (
            (2, 1, 2, 4),
            (13, 1, 13, 4),
            (4, 3, 4, 6),
            (11, 3, 11, 6),
            (2, 9, 2, 12),
            (13, 9, 13, 12),
            (5, 11, 7, 11),
            (9, 11, 11, 11),
        ),
        "enemies": (
            ("pooka", 2, 2, 1),
            ("pooka", 13, 2, 1),
            ("fygar", 4, 4, 1),
            ("fygar", 11, 4, 1),
            ("pooka", 2, 10, 3),
            ("pooka", 13, 10, 3),
            ("fygar", 6, 11, 0),
            ("fygar", 10, 11, 2),
        ),
        "rocks": (
            (5, 1),
            (10, 1),
            (2, 6),
            (13, 6),
            (7, 8),
        ),
    },
    # Round 12+: Master Arcade Gauntlet - 8 enemies (3 Pookas, 5 Fygars, 5 Rocks)
    {
        "tunnels": (
            (1, 2, 4, 2),
            (11, 2, 14, 2),
            (3, 6, 5, 6),
            (10, 6, 12, 6),
            (1, 9, 4, 9),
            (11, 9, 14, 9),
            (3, 12, 6, 12),
            (9, 12, 12, 12),
        ),
        "enemies": (
            ("fygar", 2, 2, 0),
            ("fygar", 12, 2, 2),
            ("pooka", 4, 6, 0),
            ("pooka", 11, 6, 2),
            ("fygar", 2, 9, 0),
            ("fygar", 12, 9, 2),
            ("pooka", 4, 12, 0),
            ("fygar", 10, 12, 2),
        ),
        "rocks": (
            (2, 4),
            (13, 4),
            (5, 8),
            (10, 8),
            (7, 9),
        ),
    },
)


def get_round_layout(round_num):
    r = max(1, int(round_num))
    if r <= len(ROUND_LAYOUTS):
        return ROUND_LAYOUTS[r - 1]
    # Like Namco Dig Dug, higher rounds cycle mid/late layouts with escalating speed
    cycle_idx = 4 + ((r - len(ROUND_LAYOUTS) - 1) % (len(ROUND_LAYOUTS) - 4))
    return ROUND_LAYOUTS[cycle_idx]


def get_round_params(round_num, difficulty=0):
    """Compute speeds and timers tuned to match authentic 1982 Namco Dig Dug feel."""
    r = max(1, int(round_num))
    hard_boost = 1.12 if difficulty >= 1 else 1.0

    # Dig Dug speeds: brisk in open tunnels, ~72% while cutting fresh dirt
    dd_walk_speed = 43.0
    dd_dig_speed = 31.0

    # Enemy base speed scales gently across rounds toward Dig Dug's walk speed
    tier = min(14, r - 1)
    enemy_speed = (31.5 + tier * 1.05) * hard_boost
    if enemy_speed > 47.0:
        enemy_speed = 47.0

    ghost_speed = enemy_speed * 0.62

    # Ghost interval (seconds before trapped/patrolling enemy ghosts through dirt)
    ghost_interval = max(3.6, (9.2 - tier * 0.36) / hard_boost)

    # Deflation duration per pump stage (seconds)
    deflate_stage_time = max(0.78, (1.55 - tier * 0.045) / hard_boost)

    # Fygar fire breath cooldown
    fire_interval = max(2.8, (5.8 - tier * 0.20) / hard_boost)

    # Hurry-Up timer
    hurry_time = max(34.0, 52.0 - tier * 0.9)

    return {
        "dd_walk_speed": dd_walk_speed,
        "dd_dig_speed": dd_dig_speed,
        "enemy_speed": enemy_speed,
        "ghost_speed": ghost_speed,
        "ghost_interval": ghost_interval,
        "deflate_stage_time": deflate_stage_time,
        "fire_interval": fire_interval,
        "hurry_time": hurry_time,
    }
