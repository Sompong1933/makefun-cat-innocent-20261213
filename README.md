# The Cat Has No Comment

![make.fun bounty](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)
![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/Sompong1933/makefun-cat-innocent-20261213/rank.svg)
![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/Sompong1933/makefun-cat-innocent-20261213/reward.svg)

An entry for make.fun's
[One Image: The Cat Is Innocent](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
bounty ($2 in USDC).

A grey cat sits up very straight beside a flowerpot it definitely did
not knock over: halo polished, eyes enormous, speech bubble containing
only three dots. The evidence disagrees — spilled soil, a sprawled
plant, and a trail of muddy pawprints leading straight to the cat's
one dirty paw, with a speck of soil still on its cheek.

## How it works

`main.py` uses only the Python 3 standard library. It paints the scene
into a pixel buffer with scanline span fills (ellipses, polygons,
thick strokes, pawprints), then encodes the 1024×1024 result as a PNG
by hand with `zlib` and `struct`. The render is deterministic and
takes well under a second.

## Run it

```sh
python3 main.py
```

This writes the picture to `/output/entry.png` (creating `/output`
if needed) and drops a best-effort `entry.png` copy in the working
directory.

## License

MIT — see `LICENSE`.
