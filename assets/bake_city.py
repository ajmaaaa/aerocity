"""Bake the original models into a seekable texture pyramid: python -m assets.bake_city."""
import json
from pathlib import Path
import struct
import zlib

import pygame

from assets.components import architecture, skyline
from assets.components.airfield import make_airfield
from assets.components.canopy import make_tree
from assets.components.festival import make_square
from assets.components.harbor import make_harbor
from assets.components.precincts import make_precinct
from assets.components.sunlight import tree_print
from config import BUILDING_META_UI


TILE = 448


def models():
    for kind in BUILDING_META_UI:
        if kind in ('Bianglala','KincirAngin'):
            continue  # animated in world space
        if kind == 'AlunAlun':
            for weather in ('spring','summer','rain','snowfall','winter'):
                yield kind,0,weather,(*make_square(weather,hd=True),None)
            continue
        if kind=='Taman':
            yield 'TamanDasar',0,'spring',make_precinct('TamanDasar',0)
        if kind in ('Mercusuar','Pelabuhan','PelabuhanMarina'):
            yield kind,0,'spring',make_harbor(kind)
        elif kind == 'Bandara':
            for part,image in zip(('Bandara','BandaraTerminal'),make_airfield(),strict=True):
                yield part,0,'spring',image
        else:
            if kind in architecture.WIDTHS:
                fn = architecture.make_sprite
            elif kind in skyline.KINDS:
                fn = skyline.make_tower
            else:
                fn = make_precinct
            for variant in range(3 if fn != make_precinct or kind=='Minimarket' else 1):
                yield kind,variant,'spring',fn(kind,variant)
    for kind in ('PohonSakura','PohonPinus','PohonBulat','PohonPalem'):
        for weather in ('spring','summer','rain','winter'):
            for i in range(3):
                tree = make_tree(kind,i,weather)
                yield kind,i,weather,(*tree,tree_print(tree))


def snow_cap(image):
    # The upper silhouette collects snow, but recessed walls and windows don't.
    # Remove the vertical faces by intersecting with a short horizontal offset.
    original = pygame.mask.from_surface(image)
    top = original.copy()
    depth = max(4,round(image.get_width()*.017))
    top.erase(original,(0,depth))
    top = top.overlap_mask(original,(depth//3,0))
    top = top.overlap_mask(original,(-depth//3,0))
    cap = top.to_surface(setcolor=(182,210,219,241),unsetcolor=(0,0,0,0))
    top.erase(original,(0,round(depth*.72)))
    top.to_surface(cap,setcolor=(245,249,246,255),unsetcolor=None)
    return cap


def chunk(stream, image, area):
    patch = image.subsurface(area)
    if not patch.get_bounding_rect().width:
        return None
    data = zlib.compress(pygame.image.tobytes(patch,'BGRA'),4)
    pos = stream.tell()
    stream.write(data)
    return pos,len(data)


def levels(stream, kind, model):
    image, lights, (ax,ay), shadow = model
    w,h = image.get_size()
    coat = None if kind.startswith(('Pohon','Pelabuhan')) or kind=='AlunAlun' else snow_cap(image)
    layers = [layer.premul_alpha() if layer is not None else None for layer in (image,lights,coat)]
    pyramid = []
    width,height = w,h
    while True:
        tiles = []
        for y in range(0,height,TILE):
            for x in range(0,width,TILE):
                rect = pygame.Rect(x,y,min(TILE,width-x),min(TILE,height-y))
                body = chunk(stream,layers[0],rect)
                if body is not None:
                    parts = [chunk(stream,layer,rect) if layer is not None else None for layer in layers[1:]]
                    tiles.append((*rect,body,*parts))
        pyramid.append((width,height,tiles))
        if width <= 48:
            break
        width,height = width//2,max(1,height//2)
        layers = [pygame.transform.smoothscale(layer,(width,height)) if layer is not None else None for layer in layers]
    stamp = None
    if shadow and kind not in ('Bandara','Pelabuhan','PelabuhanMarina'):
        pic,footprint = shadow
        stamp = (*footprint,pic.get_size(),chunk(stream,pic,pic.get_rect()))
    return ax/w,ay/w,w,pyramid[::-1],stamp


def bake():
    out = Path(__file__).with_name('city.pak')
    dest = out.with_suffix('.tmp')
    meta = {}
    with dest.open('wb') as f:
        for kind,variant,season,model in models():
            variants = meta.setdefault(kind,{}).setdefault(season,[])
            if len(variants)!=variant:
                raise ValueError(f'Non-sequential variant of {kind}: {variant}')
            variants.append(levels(f,kind,model))
            del model
        index = json.dumps(meta,separators=(',',':')).encode('ascii')
        f.write(index)
        f.write(struct.pack('<I',len(index)))
    dest.replace(out)
    print(f'{len(meta)} model families, {out.stat().st_size/1048576:.1f} MiB on disk')


if __name__ == '__main__':
    bake()
