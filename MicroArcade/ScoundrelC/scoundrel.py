"""Rules engine for Scoundrel (Zach Gage and Kurt Bieg's 44-card game)."""
import random

MAX_HEALTH = 20


def make_deck():
    """Create 26 monsters, 9 weapons and 9 potions (no red aces/faces)."""
    cards = []
    for suit in (1, 3):  # clubs and spades: 2 through ace
        for value in range(2, 15):
            cards.append((suit, value))
    for value in range(2, 11):
        cards.append((2, value))  # diamonds: weapons
        cards.append((0, value))  # hearts: potions
    return cards


def card_kind(card):
    suit, _ = card
    if suit in (1, 3):
        return "monster"
    return "weapon" if suit == 2 else "potion"


class ScoundrelGame:
    def __init__(self, rng=None):
        self._rng = rng if rng is not None else random
        self.new_game()

    def new_game(self, deck=None):
        self.deck = list(make_deck() if deck is None else deck)
        shuffle = getattr(self._rng, "shuffle", None)
        if shuffle is not None:
            shuffle(self.deck)
        else:
            # The Tiny Game Engine's MicroPython random module has randint,
            # but not all firmware builds expose random.shuffle.
            randint = getattr(self._rng, "randint", None)
            getrandbits = getattr(self._rng, "getrandbits", None)
            for i in range(len(self.deck) - 1, 0, -1):
                j = randint(0, i) if randint is not None else getrandbits(16) % (i + 1)
                self.deck[i], self.deck[j] = self.deck[j], self.deck[i]
        self.room = []
        self.health = MAX_HEALTH
        self.weapon = None  # (card, last monster value used against)
        self.weapon_stack = []
        self.room_potion_used = False
        self.resolved_this_room = 0
        self.fled_last_room = False
        self.last_card = None
        self.rooms_entered = 1
        self.state = "playing"
        self.result = ""
        self.score = 0
        self._fill_room()

    @property
    def final_room(self):
        # Once the draw pile is empty, every card currently in the room must be
        # faced; there can be no carried card or room avoidance.
        return not self.deck

    @property
    def can_flee(self):
        return (self.state == "playing" and len(self.room) == 4 and
                not self.final_room and not self.fled_last_room and
                self.resolved_this_room == 0)

    def _fill_room(self):
        while len(self.room) < 4 and self.deck:
            self.room.append(self.deck.pop())

    def _finish(self):
        if self.health <= 0:
            remaining = sum(c[1] for c in self.deck + self.room
                            if card_kind(c) == "monster")
            self.score = self.health - remaining
            self.state = "gameover"
            self.result = "DEFEAT"
        elif not self.deck and not self.room:
            self.state = "gameover"
            self.result = "ESCAPED"
            self.score = self.health
            if self.health == MAX_HEALTH and self.last_card is not None and card_kind(self.last_card) == "potion":
                self.score += self.last_card[1]

    def flee(self):
        if not self.can_flee:
            return False
        # pop() draws the top of the list, so prepend the reversed room to make
        # the fled cards return in their original left-to-right order.
        self.deck[0:0] = self.room[::-1]
        self.room = []
        self.fled_last_room = True
        self.resolved_this_room = 0
        self.room_potion_used = False
        self.rooms_entered += 1
        self._fill_room()
        return True

    def weapon_can_fight(self, card):
        if self.weapon is None:
            return False
        last_value = self.weapon[1]
        return last_value is None or card[1] <= last_value

    def play(self, index, use_weapon=True):
        """Resolve one room card. Returns action text or None if not legal."""
        if self.state != "playing" or index < 0 or index >= len(self.room):
            return None
        card = self.room.pop(index)
        kind, value = card_kind(card), card[1]
        self.last_card = card
        self.fled_last_room = False
        if kind == "potion":
            healed = 0
            if not self.room_potion_used:
                healed = min(value, MAX_HEALTH - self.health)
                self.health += healed
                self.room_potion_used = True
            message = "HEALED +%d" % healed if healed else "POTION WASTED"
        elif kind == "weapon":
            # Replacing a weapon discards its old weapon and all trophies.
            self.weapon = (card, None)
            self.weapon_stack = []
            message = "WEAPON EQUIPPED"
        else:
            if use_weapon and self.weapon_can_fight(card):
                weapon_card, _ = self.weapon
                damage = max(0, value - weapon_card[1])
                self.weapon = (weapon_card, value)
                self.weapon_stack.append(card)
                message = "WEAPON HIT -%d" % damage
            else:
                damage = value
                message = "BARE HANDS -%d" % damage
            self.health -= damage
        self.resolved_this_room += 1
        if self.health <= 0:
            self._finish()
            return message

        # A normal room resolves exactly three cards, carrying one into the
        # next room. In the final room (no draw pile), resolve every card.
        if not self.deck:
            self._fill_room()  # no-op; preserve all remaining final-room cards
        elif self.resolved_this_room >= 3:
            self.resolved_this_room = 0
            self.rooms_entered += 1
            self.room_potion_used = False
            self._fill_room()
        self._finish()
        return message
