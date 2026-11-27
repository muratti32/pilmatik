"""Referans modeller: basılmayan, yalnızca montajda ve testlerde kullanılan vekil katılar."""

from __future__ import annotations

from build123d import Box, Cylinder, Part, Rot

from pilmatik_cad.params import Battery

# Silindirik pil ve çubuk eksenleri X'tir (ağızdan yan yatık girerler).


def battery_proxy(battery: Battery) -> Part:
    """Pil vekili, orijinde ortalı. Silindir piller: ekseni X. 9V: X=uzun kenar, Y=geniş yüz,
    Z=kalınlık; düz yüzü (X×Y) aşağı bakar."""
    if battery.box is not None:
        b = battery.box
        return Box(b.x, b.y, b.z)
    assert battery.diameter is not None and battery.length is not None
    return Rot(Y=90) * Cylinder(battery.diameter / 2, battery.length)


def long_bar(length: float, thickness: float) -> Part:
    """Ağız genişliğini sınamak için ince uzun çubuk; ekseni X, orijinde ortalı."""
    return Box(length, thickness, thickness)
