## Audio for the Umby&Glow -> Thumby Color port.
##
## The original drove a PWM output with viper wavetables. The Thumby Color
## engine provides ``engine_audio`` plus ``ToneSoundResource`` (a programmable
## tone generator with a settable ``frequency``). Each sound effect is a tone
## resource; ``play`` stops any current sound and starts the requested one.

import engine_audio
import engine_resources


def _tone(freq):
    s = engine_resources.ToneSoundResource()
    s.frequency = freq
    return s


# Sound effect tone resources (frequency in Hz).
death = _tone(180)
grapple_launch = _tone(900)
rocket_bang = _tone(120)
rocket_flight = _tone(320)
rocket_kill = _tone(660)
worm_jump = _tone(520)


def play(sound, duration=30, loop=False):
    """Play a sound effect. ``duration``/``loop`` are accepted for API
    compatibility with the original PWM engine; the tone resource plays a
    short burst once."""
    try:
        engine_audio.stop()
        engine_audio.play(sound)
    except Exception:
        pass


def audio_tick():
    """Per-tick audio update. Tones are fire-and-forget, so this is a no-op."""
    return
