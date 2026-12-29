"""Measure a closed Silica superflat save without loading or changing it."""
import argparse
import json
import sys
import zlib
from collections import Counter
from pathlib import Path

from runtime import nbt_read

IGNORE = {'air', 'cave_air', 'void_air', 'bedrock', 'dirt', 'grass_block'}
REDSTONE = {'redstone_wire', 'repeater', 'comparator', 'redstone_torch',
            'redstone_wall_torch', 'redstone_lamp', 'stone_button', 'lever', 'oak_button'}


def chunks(region):
    for path in sorted(region.glob('r.*.mca')):
        data = path.read_bytes()
        for i in range(0, 4096, 4):
            off = int.from_bytes(data[i:i+3], 'big') * 4096
            if not off:
                continue
            end = off + 4 + int.from_bytes(data[off:off+4], 'big')
            if data[off+4] != 2:
                raise ValueError(f'Expected zlib chunk in {path} at {off}')
            yield nbt_read.parse(zlib.decompress(data[off+5:end]))


def name(tag):
    raw = tag if isinstance(tag, str) else tag.get('id', tag.get(''))
    return raw.split(':')[-1]


def measure(world):
    dimension = world / 'dimensions/minecraft/overworld'
    tickets = nbt_read.read(dimension / 'data/minecraft/chunk_tickets.dat')['data']['tickets']
    forced = {tuple(t['chunk_pos']) for t in tickets if t['type']=='minecraft:forced'}
    counts = Counter()
    xs, ys, zs, active = set(), set(), set(), set()
    columns = occupied = 0
    for chunk in chunks(dimension / 'region'):
        cx, cz = chunk['xPos'], chunk['zPos']
        seen = set()
        for sec in chunk.get('sections', []):
            state = sec.get('block_states', {})
            pal = [name(tag) for tag in state.get('palette', [])]
            keep = [None if k in IGNORE else k for k in pal]
            if not any(keep):
                continue
            y0 = sec['Y'] * 16
            if len(pal) == 1:
                counts[pal[0]] += 4096
                seen.update(range(256))
                ys.update(range(y0, y0+16))
                if pal[0] in REDSTONE:
                    active.add((cx, cz))
                continue
            width = max(4, (len(pal)-1).bit_length())
            per_word, mask = 64 // width, (1 << width)-1
            data = state['data']
            for i in range(4096):
                block = keep[(data[i//per_word] >> ((i%per_word)*width)) & mask]
                if block is None:
                    continue
                seen.add(i & 255)
                ys.add(y0 + (i >> 8))
                counts[block] += 1
                if block in REDSTONE:
                    active.add((cx, cz))
        if seen:
            occupied += 1
            columns += len(seen)
            xs.update(16*cx + (p & 15) for p in seen)
            zs.update(16*cz + (p >> 4) for p in seen)
    x, y, z = (max(axis)-min(axis)+1 for axis in (xs, ys, zs))
    return dict(world=world.name, size_xyz=[x, y, z], bounds_xz_area=x*z,
                bounds_volume=x*y*z, occupied_xz_columns=columns,
                placed_blocks=sum(counts.values()), occupied_chunks=occupied,
                redstone_chunks=len(active), forced_chunks=len(forced),
                unforced_redstone_chunks=sorted(active-forced),
                wire=counts['redstone_wire'], repeaters=counts['repeater'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('world', type=Path, nargs='+')
    for folder in parser.parse_args().world:
        print(json.dumps(measure(folder), ensure_ascii=False, indent=2))
