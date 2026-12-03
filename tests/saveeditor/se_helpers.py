"""Helpers for the save editor tests: synthetic s1 bytes and a fake save for the story functions."""
import struct


# ------------------------------------------------------------------------------------------------ synthetic s1
def i32(v):
    """The little-endian bytes of an int32."""
    return struct.pack('<i', v)


def build_s1_parts(new_layout, loc_bool=1, loc_byte=7):
    """Synthetic `s1` bytes from the start to the unit array. All lists are empty.

    Args:
        new_layout: `True` gives the layout of version 0x39 saves: 5 more bytes (a bool and a byte) at the
            end of the location section, and 2 more empty maps. `False` gives the layout of version 0x34 saves.
        loc_bool: The `int32` value of the bool that only the new layout has.
        loc_byte: The value of the byte that only the new layout has.

    Returns:
        `(bytes, location_length)`: The `s1` bytes, and the length of the location section in them.
    """
    b = i32(0x39 if new_layout else 0x34) + b'\x00' + struct.pack('<Q', 0)   # head
    b += i32(0) + i32(0)                         # story chart, dialogue selections
    b += i32(0) * 5                              # 5 FStrings
    b += i32(0) + i32(0) + i32(0)                # records, FString list, int32
    b += i32(0) * 4 + i32(0) * 256               # 4 int32, 256 bools
    b += i32(0) + i32(0) + i32(0)                # 2 maps, int32
    b += i32(0) * 8                              # convictions
    b += i32(0) + i32(0) * 3                     # 1 set and 3 sets
    b += i32(0) + i32(0) + i32(0) + i32(0)       # bool (0: no list), int32, list, int32
    b += i32(0) + i32(0) + i32(0)                # FString 'None' (empty), 2 int32
    b += i32(0) * 8 + i32(0)                     # 8 bools, pickups
    loc = i32(0) + i32(0) * 4 + struct.pack('<6f', *([0.0] * 6)) + b'\x00'
    loc += i32(0) * 2 + i32(0) + i32(0) * 2 + i32(0)
    if new_layout:
        loc += i32(loc_bool) + bytes([loc_byte])
    loc += i32(0)
    b += loc
    b += i32(0) + b'\x00' + i32(0) + i32(0) * 4 + i32(0)     # records, u8, int32, 4 bools, list
    b += i32(0) * (12 if new_layout else 10)     # the inventory-style maps
    b += i32(0)                                  # orders
    b += i32(0) * 4                              # 4 lists
    return b, len(loc)


class FakeSave:
    """A small fake of `model.Save` for `story.recruit_now` and `recruit_candidates`.

    Each unit record is 20 bytes. The byte of the party condition is 7 bytes before the end of the record, as in
    the records of a game save.
    """

    def __init__(self, units):
        """`units`: A list of tuples `(unit id, party state, level)`."""
        self.s1 = bytearray()
        self.unit_recs = []
        self.levels = {}
        for uid, state, level in units:
            start = len(self.s1)
            rec = bytearray(20)
            rec[20 - 7] = state
            self.s1 += rec
            self.unit_recs.append((uid, start, len(self.s1)))
            self.levels[uid] = level
        self.dirty = False
        self.history = []
        self.reparse_calls = 0

    def unit_record(self, uid):
        for u, s, e in self.unit_recs:
            if u == uid:
                return s, e
        raise KeyError(uid)

    def unit_info(self, uid):
        return {'stats': {'level': self.levels[uid]}, 'jobs': []}

    def reparse(self):
        self.reparse_calls += 1

    def party_state(self, uid):
        return self.s1[self.unit_record(uid)[1] - 7]
