"""Reproject shapefiles to WGS84 GeoJSON for the swipe map site.

Run from /home/jic823/swipe_map.
"""
from pathlib import Path
import json
import pyogrio
from pyproj import Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform as shp_transform

ROOT = Path(__file__).parent
DATA_OUT = ROOT / "site" / "data"
DATA_OUT.mkdir(parents=True, exist_ok=True)

# (input_path, output_name, optional_bbox_clip_latlon)
SHAPEFILES = [
    ("/tmp/swipe_unzip/1865/Industry.shp", "Industry_1865-75.geojson", None),
    ("/tmp/swipe_unzip/1893/Industry.shp", "Industry_1893-95.geojson", None),
    (ROOT / "1911_areas.shp", "Areas_1911.geojson", None),
    (ROOT / "CityOfLondon.shp", "CityOfLondon.geojson", None),
    (ROOT / "GreaterLondon1851RegDistricts.shp", "GreaterLondon_1851.geojson", None),
    (ROOT / "WestHam1911.shp", "WestHam_1911.geojson", None),
    (ROOT / "lccborder.shp", "LCC_Border.geojson", None),
]

# Clip the huge TQ_TidalWater to a London-area bbox (roughly LCC + Thames estuary near London)
LONDON_BBOX = (-0.55, 51.35, 0.35, 51.70)  # minx, miny, maxx, maxy (WGS84)


def _round_geom(g):
    if g is None or g.is_empty:
        return g
    return shp_transform(lambda x, y, z=None: (round(x, 6), round(y, 6)), g)


def reproject_to_4326(src_path: Path, dst_path: Path):
    gdf = pyogrio.read_dataframe(str(src_path))
    if gdf.crs is None:
        raise RuntimeError(f"{src_path} has no CRS")
    if str(gdf.crs).upper() not in ("EPSG:4326", "WGS 84"):
        gdf = gdf.to_crs(4326)
    before = len(gdf)
    gdf = gdf[~gdf.geometry.isna()].copy()
    gdf["geometry"] = gdf["geometry"].apply(_round_geom)
    pyogrio.write_dataframe(gdf, str(dst_path), driver="GeoJSON")
    dropped = before - len(gdf)
    note = f" ({dropped} null geoms dropped)" if dropped else ""
    print(f"  wrote {dst_path.name}  ({len(gdf)} features){note}")


def clip_tidal_water(src: Path, dst: Path, bbox):
    from shapely.geometry import box

    clip_poly = box(*bbox)
    with open(src) as f:
        data = json.load(f)
    kept = []
    for feat in data["features"]:
        if feat.get("geometry") is None:
            continue
        g = shape(feat["geometry"])
        if g.intersects(clip_poly):
            g2 = g.intersection(clip_poly)
            if g2.is_empty:
                continue
            g2 = _round_geom(g2)
            feat["geometry"] = mapping(g2)
            kept.append(feat)
    data["features"] = kept
    with open(dst, "w") as f:
        json.dump(data, f)
    print(f"  clipped {dst.name}  ({len(kept)} features)")


def copy_and_shrink(src: Path, dst: Path):
    with open(src) as f:
        data = json.load(f)
    # round coordinates
    for feat in data["features"]:
        if feat.get("geometry") is None:
            continue
        g = shape(feat["geometry"])
        feat["geometry"] = mapping(_round_geom(g))
    with open(dst, "w") as f:
        json.dump(data, f)
    print(f"  copied {dst.name}  ({len(data['features'])} features)")


def main():
    print("Reprojecting shapefiles...")
    for src, name, _ in SHAPEFILES:
        reproject_to_4326(Path(src), DATA_OUT / name)

    print("\nStaging GeoJSON layers...")
    for name in ("Docks.geojson", "Water_1895.geojson",
                 "Water_First_Series.geojson", "Lower_River_Lea.geojson"):
        copy_and_shrink(ROOT / name, DATA_OUT / name)

    print("\nClipping TQ_TidalWater to London bbox...")
    clip_tidal_water(ROOT / "TQ_TidalWater.geojson",
                     DATA_OUT / "TQ_TidalWater.geojson",
                     LONDON_BBOX)


if __name__ == "__main__":
    main()
