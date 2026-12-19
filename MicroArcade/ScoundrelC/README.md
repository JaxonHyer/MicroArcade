# ScoundrelC

Scoundrel is a single-player dungeon crawl played with a 44-card deck. This version is made for the 128×128 Thumby Color display and uses the same playing-card sprite sheet as TinyCircuits' Solitaire game.

## Rules implemented

- Start at 20 health. All clubs and spades (2–Ace) are monsters valued 2–14; diamonds 2–10 are weapons; hearts 2–10 are potions. Red aces, red face cards, and jokers are out of the deck.
- Reveal four cards per room. Resolve three in any order and carry the fourth forward. In the final room, resolve every remaining card.
- A weapon is binding: equipping a diamond replaces your current weapon and its monster stack. Weapon combat deals `max(0, monster − weapon)` damage, stacks the monster on the weapon, and then restricts that weapon to monsters no stronger than its last weapon kill. Bare-handed combat is always available.
- Potions heal up to 20, but only the first potion resolved in each room heals.
- Before playing a card, you may flee a room by putting all four cards at the bottom of the dungeon. You cannot flee consecutive rooms or the final room.
- Health at zero or below ends the game. Clearing the dungeon wins; score is remaining health, with the original full-health last-potion bonus. A defeat score subtracts the values of monsters still in the room and deck from the resulting health.

## Controls

- **Left / Right:** select a room card.
- **A:** resolve the selected card.
- **Up:** toggle weapon / bare-handed combat when the weapon can fight that monster.
- **B:** flee before resolving a card, when allowed.
- **Menu:** start a fresh run.
- On the title screen, **A** starts; on the result screen, **A** starts again and **B** returns to title.

## Card art attribution

`assets/cards.bmp` is `BiggerCards2.bmp` from the `Solitaire` game in [TinyCircuits/TinyCircuits-Thumby-Color-Games](https://github.com/TinyCircuits/TinyCircuits-Thumby-Color-Games/tree/main/Solitaire), used as requested. It contains the original 13×5 card frames (including the card back) and is cropped at runtime to display the standard card faces.
