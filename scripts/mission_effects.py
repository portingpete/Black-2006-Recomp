"""Edit the two character-impact flash particles in a retail LevelDat TIGR bank."""

from collections import Counter
import struct


def red_hit_effects(path):
    data = bytearray(path.read_bytes())

    def word(at):
        return struct.unpack_from("<I", data, at)[0]

    bank = word(0x350)
    if word(0) != 17 or data[bank:bank + 4] != b"TIGR" or word(bank + 4) != 33:
        raise ValueError(f"unsupported particle bank in {path}")
    dictionary = bank + word(bank + 8)
    tag, count, table = struct.unpack_from("<QII", data, dictionary)
    if tag != 0x6E126AD56BBEF600 or count > (len(data) - dictionary - table) // 16:
        raise ValueError(f"invalid TIGR group dictionary in {path}")
    emitters = bank + word(bank + 0x10)
    particles = bank + word(bank + 0x28)
    emitter_count = struct.unpack_from("<H", data, bank + 0x30)[0]
    particle_count = struct.unpack_from("<H", data, bank + 0x36)[0]
    if emitters + emitter_count * 52 > len(data) or particles + particle_count * 224 > len(data):
        raise ValueError(f"incomplete TIGR tables in {path}")
    descriptors = [struct.unpack_from("<HH", data, emitters + 52 * i) for i in range(emitter_count)]
    particle_uses = Counter(descriptors)
    emitter_uses = Counter()
    hits = []
    for i in range(count):
        group = dictionary + word(dictionary + table + i * 16 + 8)
        children = [c for c in struct.unpack_from("<8h", data, group + 14) if c != -1]
        if any(c < 0 or c >= emitter_count for c in children):
            raise ValueError(f"invalid emitter in {path}")
        emitter_uses.update(children)
        if data[group:group + 13] == b"IM_A_GUY_V01\0":
            hits.append(children)
    if len(hits) != 1:
        raise ValueError(f"expected one character-hit group in {path}")

    flashes = []
    for emitter in hits[0]:
        kind, index = descriptors[emitter]
        if kind != 1 or index >= particle_count:
            raise ValueError(f"unexpected character-hit particle in {path}")
        particle = particles + index * 224
        # The texture pointer is relative to this particle's own record.
        texture = particle + word(particle + 0x60)
        if data[texture + 0x44:texture + 0x4C] == b"Blast01\0":
            if emitter_uses[emitter] != 1 or particle_uses[(kind, index)] != 1:
                raise ValueError(f"character-hit flash is shared with another emitter in {path}")
            flashes.append(particle)
    if len(flashes) != 2:
        raise ValueError(f"expected two character-hit flashes in {path}")
    for particle in flashes:
        struct.pack_into("<3f", data, particle, 0.65, 0.025, 0.02)
        struct.pack_into("<3f", data, particle + 16, 0.32, 0.012, 0.01)
    path.write_bytes(data)
