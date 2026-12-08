## 2-player serial comms stub for the single-player Thumby Color port.
##
## The original Umby&Glow coordinated a second Thumby over UART (comms.py).
## The Thumby Color port is single-player, so ``comms()`` always reports "no
## peer". ``inbuf``/``outbuf`` are kept as plain 16-byte buffers because the
## script/dialog system uses ``outbuf[14]`` and ``inbuf[14]`` as the
## talk/battle flag plumbing regardless of whether a peer exists.

inbuf = bytearray(16)
outbuf = bytearray(16)


def comms():
    return False
