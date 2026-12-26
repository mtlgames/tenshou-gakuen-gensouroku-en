import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools/debug"))
import mc  # noqa: E402
import save  # noqa: E402


def block():
    b = bytearray(save.SLOT)
    b[:4] = b"SCR1"
    struct.pack_into("<I", b, save.MONEY[0], 1000)
    struct.pack_into("<I", b, 4, save.checksum(b))
    return bytes(b)


def test_edit_rewrites_fields_and_checksum():
    data = bytes(save.SLOT0) + block()
    out = save.edit(data, 1, money=9999999, family="伊波")
    new = out[save.SLOT0:]
    assert [struct.unpack_from("<I", new, off)[0] for off in save.MONEY] == [9999999, 9999999]
    assert new[0xA76:0xA7D] == "伊波".encode("cp932").ljust(7, b"\0")
    assert struct.unpack_from("<I", new, 4)[0] == save.checksum(new)
    assert len(out) == len(data)


def test_edit_refuses_long_name_and_bad_slot():
    data = bytes(save.SLOT0) + block()
    for kwargs in ({"slot": 1, "family": "鬱鬱鬱鬱"}, {"slot": 2}):
        try:
            save.edit(data + bytes(save.SLOT), **kwargs)
        except ValueError:
            continue
        raise AssertionError(kwargs)


def test_ecc_of_blank_chunk():
    # a blank 128-byte chunk: all parities zero, stored inverted
    assert mc._ecc128(bytes(128)) == bytes([0x77, 0x7F, 0x7F])
