"""Geometrik test yardımcıları: baskı sınırına sığma, çakışma hacmi, en kısa mesafe, süpürme."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypeAlias

from build123d import Axis, Location, Shape, ShapeList, Vector, VectorLike

from pilmatik_cad.params import PrintBounds

# build123d'nin Shape'i OCP TopoDS tipine göre geneldir; OCP'nin tip bilgisi olmadığından Any.
AnyShape: TypeAlias = Shape[Any]

# Sınır kutusu karşılaştırmasında sayısal gürültü payı (mm).
_EPS = 1e-6


def fits_print_bounds(shape: AnyShape, bounds: PrintBounds) -> bool:
    """Parça, baskı yönünde (olduğu gibi) parça sınırına sığıyor mu."""
    size = shape.bounding_box(optimal=True).size
    limit = bounds.part_limit
    pairs = ((size.X, limit.x), (size.Y, limit.y), (size.Z, limit.z))
    return all(extent <= allowed + _EPS for extent, allowed in pairs)


def overlap_volume(a: AnyShape, b: AnyShape) -> float:
    """İki katının kesişim hacmi (mm³). Ayrık ya da yalnız yüzeyle değen katılarda 0.

    Kesişim katı katı alınır: Part/Compound düzeyinde `intersect` değme yüzeylerini döndürüp
    katı kesişimi atlayabiliyor.
    """
    total = 0.0
    for solid_a in a.solids():
        for solid_b in b.solids():
            common = solid_a.intersect(solid_b)
            if common is None:
                continue
            pieces = common if isinstance(common, ShapeList) else [common]
            total += float(sum(piece.volume for piece in pieces))
    return max(total, 0.0)


def min_distance(a: AnyShape, b: AnyShape) -> float:
    """İki katı arasındaki en kısa mesafe (mm). Değen ya da kesişen katılarda 0."""
    if overlap_volume(a, b) > 0:
        return 0.0
    return float(a.distance_to(b))


def sweep(shape: AnyShape, poses: Sequence[Location]) -> AnyShape:
    """Katının verilen konumlardan geçerken kapladığı hacim (konumların birleşimi).

    Ayrık örnekleme: adımlar katının yol boyunca boyundan küçük seçilmeli ki ara konumlar
    boşluk bırakmasın.
    """
    if not poses:
        raise ValueError("süpürme için en az bir konum gerekir")
    placed = [shape.moved(pose) for pose in poses]
    first, *rest = placed
    if not rest:
        return first
    return first.fuse(*rest).clean()


def linear_poses(start: VectorLike, end: VectorLike, steps: int) -> list[Location]:
    """`start`'tan `end`'e doğru boyunca `steps` aralıkla eşit ötelemeler (uçlar dahil)."""
    if steps < 1:
        raise ValueError("steps en az 1 olmalı")
    a, b = Vector(start), Vector(end)
    return [Location(a + (b - a) * (i / steps)) for i in range(steps + 1)]


def rotation_poses(axis: Axis, start_deg: float, end_deg: float, steps: int) -> list[Location]:
    """`axis` etrafında `start_deg`'den `end_deg`'e eşit dönüşler (uçlar dahil)."""
    if steps < 1:
        raise ValueError("steps en az 1 olmalı")
    origin = Location(axis.position)
    back = Location(-axis.position)
    poses = []
    for i in range(steps + 1):
        angle = start_deg + (end_deg - start_deg) * (i / steps)
        spin = Location((0, 0, 0), tuple(axis.direction), angle)
        poses.append(origin * spin * back)
    return poses
