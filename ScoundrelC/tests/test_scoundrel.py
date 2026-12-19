import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "MicroArcade" / "ScoundrelC"))
from scoundrel import ScoundrelGame, card_kind, make_deck


class NoShuffle:
    def shuffle(self, cards):
        pass


def game(room, deck=None, health=20, weapon=None):
    g = ScoundrelGame(rng=NoShuffle())
    g.room = list(room)
    g.deck = list(deck or [])
    g.health = health
    g.weapon = weapon
    g.weapon_stack = []
    g.resolved_this_room = 0
    g.room_potion_used = False
    g.fled_last_room = False
    return g


class ScoundrelRulesTests(unittest.TestCase):
    def test_exact_44_card_deck_and_suits(self):
        deck = make_deck()
        self.assertEqual(len(deck), 44)
        self.assertEqual(sum(card_kind(c) == "monster" for c in deck), 26)
        self.assertEqual(sum(card_kind(c) == "weapon" for c in deck), 9)
        self.assertEqual(sum(card_kind(c) == "potion" for c in deck), 9)
        self.assertFalse(any(c[0] in (0, 2) and c[1] in (1, 11, 12, 13, 14) for c in deck))

    def test_card_roles_and_ace_value(self):
        self.assertEqual(card_kind((1, 14)), "monster")
        self.assertEqual(card_kind((3, 11)), "monster")
        self.assertEqual(card_kind((2, 10)), "weapon")
        self.assertEqual(card_kind((0, 2)), "potion")

    def test_weapon_damage_and_stack_restriction_includes_equal_rank(self):
        g = game([(1, 12), (3, 12), (1, 11), (2, 4)], deck=[(3, 2)], weapon=((2, 7), None), health=20)
        self.assertEqual(g.play(0), "WEAPON HIT -5")
        self.assertEqual(g.health, 15)
        self.assertEqual(g.weapon[1], 12)
        self.assertTrue(g.weapon_can_fight((3, 12)))
        self.assertEqual(g.play(0), "WEAPON HIT -5")
        self.assertEqual(g.weapon[1], 12)

    def test_weapon_unusable_stronger_monster_can_be_fought_barehanded(self):
        g = game([(3, 10), (1, 5), (1, 4), (2, 3)], deck=[(3, 2)], weapon=((2, 6), 8), health=20)
        self.assertFalse(g.weapon_can_fight(g.room[0]))
        self.assertEqual(g.play(0), "BARE HANDS -10")
        self.assertEqual(g.health, 10)
        self.assertEqual(g.weapon[1], 8)

    def test_player_can_choose_fists_to_preserve_weapon_limit(self):
        g = game([(1, 6), (3, 5), (3, 4), (2, 3)], deck=[(3, 2)], weapon=((2, 7), None))
        g.play(0, use_weapon=False)
        self.assertEqual(g.health, 14)
        self.assertIsNone(g.weapon[1])
        self.assertEqual(g.weapon_stack, [])

    def test_weapon_replacement_discards_stack_and_resets_restriction(self):
        g = game([(2, 5), (1, 4), (3, 3), (1, 2)], deck=[(0, 2)], weapon=((2, 3), 2))
        g.weapon_stack = [(1, 2)]
        g.play(0)
        self.assertEqual(g.weapon, ((2, 5), None))
        self.assertEqual(g.weapon_stack, [])

    def test_only_first_potion_in_a_room_heals_and_health_caps_at_20(self):
        g = game([(0, 8), (0, 9), (1, 2), (2, 2)], deck=[(3, 2)], health=17)
        self.assertEqual(g.play(0), "HEALED +3")
        self.assertEqual(g.health, 20)
        self.assertEqual(g.play(0), "POTION WASTED")
        self.assertEqual(g.health, 20)

    def test_room_potion_allowance_resets_after_three_resolutions(self):
        g = game([(0, 5), (1, 2), (1, 2), (3, 3)], deck=[(2, 4), (3, 2), (1, 3)], health=10)
        g.play(0)
        g.play(0)
        g.play(0)
        self.assertEqual(g.resolved_this_room, 0)
        self.assertEqual(g.rooms_entered, 2)
        self.assertFalse(g.room_potion_used)
        # Next room's carried card remains alongside the newly dealt cards.
        self.assertEqual(len(g.room), 4)

    def test_flee_pushes_room_to_bottom_and_cannot_flee_twice(self):
        room = [(1, 2), (3, 3), (0, 4), (2, 5)]
        g = game(room, deck=[(1, 6), (3, 7), (1, 8), (3, 9)], health=100)
        self.assertTrue(g.can_flee)
        self.assertTrue(g.flee())
        self.assertFalse(g.can_flee)
        self.assertEqual(g.room, [(3, 9), (1, 8), (3, 7), (1, 6)])
        # Current cards are drawn first; the avoided cards return in room order.
        for _ in range(3):
            g.play(0)
        self.assertEqual(g.room[1], room[0])

    def test_cannot_flee_after_playing_or_in_final_room(self):
        g = game([(1, 2), (1, 3), (1, 4), (1, 5)], deck=[(3, 6)])
        g.play(0)
        self.assertFalse(g.can_flee)
        final = game([(1, 2), (1, 3)], deck=[])
        self.assertTrue(final.final_room)
        self.assertFalse(final.can_flee)

    def test_final_room_requires_every_remaining_card(self):
        g = game([(1, 2), (1, 3), (1, 4), (1, 5)], deck=[])
        for _ in range(3):
            g.play(0)
        self.assertEqual(len(g.room), 1)
        self.assertEqual(g.state, "playing")
        g.play(0)
        self.assertEqual(g.state, "gameover")
        self.assertEqual(g.result, "ESCAPED")

    def test_death_score_subtracts_all_unresolved_monsters(self):
        g = game([(1, 5), (3, 7), (0, 2), (2, 3)], deck=[(1, 9), (0, 8)], health=4)
        g.play(0)
        self.assertEqual(g.state, "gameover")
        self.assertEqual(g.health, -1)
        self.assertEqual(g.score, -17)  # -1 health minus 7 + 9 remaining monsters

    def test_win_score_gets_last_potion_bonus_only_at_full_health(self):
        g = game([(0, 10)], deck=[], health=20)
        g.play(0)
        self.assertEqual(g.score, 30)
        g = game([(1, 2)], deck=[], health=20)
        g.play(0)
        self.assertEqual(g.score, 18)

    def test_only_three_cards_are_resolved_in_a_normal_room(self):
        g = game([(1, 2), (1, 3), (1, 4), (0, 10)], deck=[(2, 6), (3, 2), (1, 2)])
        for _ in range(3):
            g.play(0)
        self.assertEqual(len(g.room), 4)
        self.assertEqual(g.room[0], (0, 10))
        self.assertEqual(g.resolved_this_room, 0)
        self.assertEqual(g.rooms_entered, 2)


if __name__ == "__main__":
    unittest.main()
