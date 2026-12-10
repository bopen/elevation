#
# Copyright (c) 2016-2026 B-Open Solutions srl - https://bopen.eu
#

from pathlib import Path
from typing import Any

import pytest
from pytest_mock import MockerFixture

import elevation
from elevation import cache, datasource, spatial


def write_ready_tile(source: str | Path, ready: Path, **kwargs: Any) -> None:
    """Stand in for the mocked cache write: leave a tile for the cache move."""
    ready.parent.mkdir(parents=True, exist_ok=True)
    ready.write_bytes(b"tile")


def test_latlon_to_indeces_CGIAR_L1_TILE_INDECES_TRANSFORM() -> None:
    transform = datasource.CGIAR_L1_TILE_INDECES_TRANSFORM
    # values from https://srtm.csi.cgiar.org/SELECTION/inputCoord.asp
    assert datasource.latlon_to_indeces(transform, -177.5, 52.5) == (1, 2)
    assert datasource.latlon_to_indeces(transform, 177.5, -47.5) == (72, 22)
    assert datasource.latlon_to_indeces(transform, 10.1, 44.9) == (39, 4)
    assert datasource.latlon_to_indeces(transform, 14.9, 44.9) == (39, 4)
    assert datasource.latlon_to_indeces(transform, 10.1, 40.1) == (39, 4)
    assert datasource.latlon_to_indeces(transform, 14.9, 40.1) == (39, 4)


def test_latlon_to_indeces_DTED_L2_TILE_INDECES_TRANSFORM() -> None:
    transform = datasource.DTED_L2_TILE_INDECES_TRANSFORM
    # the 1 degree tiles of the SRTM1 products, e.g. N44E010 covers 10E-11E
    assert datasource.latlon_to_indeces(transform, 10.1, 44.9) == (10, 44)
    assert datasource.latlon_to_indeces(transform, -73.99, 7.056) == (-74, 7)
    assert datasource.latlon_to_indeces(transform, 15.931, -19.194) == (15, -20)
    # a whole degree is a tile node, shared by the two tiles that meet there,
    # and the half pixel makes it belong to the one that starts at the node
    assert datasource.latlon_to_indeces(transform, 10.0, 44.0) == (10, 44)


def test_latlon_to_indeces_EDH_L2_CHUNK_INDECES_TRANSFORM() -> None:
    transform = datasource.EDH_L2_CHUNK_INDECES_TRANSFORM
    # the chunks of the Copernicus store are 1 by 0.5 degrees and 192_96 is
    # the Rome region of the integration tests
    assert datasource.latlon_to_indeces(transform, 12.4, 41.9) == (192, 96)
    assert datasource.latlon_to_indeces(transform, 12.4, 41.4) == (192, 97)
    # the chunks at the north west and the south east corner of the store
    assert datasource.latlon_to_indeces(transform, -180.0, 90.0) == (0, 0)
    assert datasource.latlon_to_indeces(transform, 179.9, -89.9) == (359, 359)
    # the chunk boundaries are half a pixel outside the whole degrees, so a
    # bound on a whole degree falls in the chunk that starts there
    assert datasource.latlon_to_indeces(transform, 13.0, 41.5) == (193, 97)


def test_latlon_to_indeces_EDH_L1_CHUNK_INDECES_TRANSFORM() -> None:
    transform = datasource.EDH_L1_CHUNK_INDECES_TRANSFORM
    # the chunks of the Copernicus store are 2 by 2 degrees at 3 arc seconds,
    # 96_24 is the Rome region of the integration tests
    assert datasource.latlon_to_indeces(transform, 12.4, 41.9) == (96, 24)
    assert datasource.latlon_to_indeces(transform, 15.0, 39.9) == (97, 25)
    # the chunks at the north west and the south east corner of the store
    assert datasource.latlon_to_indeces(transform, -180.0, 90.0) == (0, 0)
    assert datasource.latlon_to_indeces(transform, 179.9, -89.9) == (179, 89)
    # an even degree is a chunk boundary, half a pixel west of it, so a bound
    # that lands on one, like 14.0, reaches the chunk that starts there
    assert datasource.latlon_to_indeces(transform, 14.0, 41.9) == (97, 24)


def test_dted_l2_tiles() -> None:
    assert list(datasource.dted_l2_tiles(10.1, 44.9, 10.1, 44.9)) == [
        ((10, 44), "N44E010")
    ]
    # NOTE this also tests int (not float) input
    assert list(datasource.dted_l2_tiles(10, 44, 11, 45)) == [((10, 44), "N44E010")]


def test_mapzen_tiles() -> None:
    # MAPZEN is the DTED L2 lattice with a subfolder in the tile name
    spec = datasource.MAPZEN_SPEC
    tiles = spec["cached_tiles"]
    kwargs = spec["cached_tiles_kwargs"]

    assert list(tiles(10.1, 44.9, 10.1, 44.9, **kwargs)) == [((10, 44), "N44/N44E010")]
    # NOTE this also tests int (not float) input
    assert list(tiles(10, 44, 11, 45, **kwargs)) == [((10, 44), "N44/N44E010")]


def test_aw3d30_tiles() -> None:
    # AW3D30 is a 1 degree lattice with a 3 digit latitude in the tile name
    spec = datasource.AW3D30_SPEC
    tiles = spec["cached_tiles"]
    kwargs = spec["cached_tiles_kwargs"]

    rome = [((12, 41), "ALPSMLC30_N041E012_DSM")]
    santiago = [((-71, -34), "ALPSMLC30_S034W071_DSM")]
    assert list(tiles(12.4, 41.8, 12.4, 41.8, **kwargs)) == rome
    assert list(tiles(-70.6, -33.42, -70.6, -33.42, **kwargs)) == santiago
    # NOTE this also tests int (not float) input
    assert list(tiles(12, 41, 13, 42, **kwargs)) == rome
    # unlike DTED L2 the tile edges are on the whole degrees, so a bound in the
    # half pixel before one reaches the tile that ends there
    assert list(tiles(11.9999, 40.9999, 12.1, 41.1, **kwargs)) == [
        ((11, 40), "ALPSMLC30_N040E011_DSM"),
        ((11, 41), "ALPSMLC30_N041E011_DSM"),
        ((12, 40), "ALPSMLC30_N040E012_DSM"),
        ((12, 41), "ALPSMLC30_N041E012_DSM"),
    ]


def test_gedtm30_tiles() -> None:
    # GEDTM30 is a single raster read in windows of 2 x 2 of its 2048 pixels blocks
    spec = datasource.GEDTM30_SPEC
    tiles = spec["cached_tiles"]
    kwargs = spec["cached_tiles_kwargs"]

    assert list(tiles(12.4, 41.8, 12.4, 41.8, **kwargs)) == [((169, 37), "37/169")]
    source = spec["prepare_tile"](ilat=37, ilon=169, **spec["prepare_tile_kwargs"])
    assert source.endswith("_v1.2.tif?srcwin=692224,151552,4096,4096")
    # the windows north of the raster are skipped
    assert list(tiles(12.4, 85.01, 12.4, 85.01, **kwargs)) == []


def test_cgiar_l1_tiles() -> None:
    assert next(datasource.cgiar_l1_tiles(10.1, 44.9, 10.1, 44.9)) == (
        (39, 4),
        "srtm_39_04",
    )
    assert next(datasource.cgiar_l1_tiles(25.50, 58.40, 27.67, 60.06)) == (
        (42, 1),
        "srtm_42_01",
    )
    assert len(list(datasource.cgiar_l1_tiles(9.9, 39.1, 15.1, 45.1))) == 9


def test_srtm_ellip_tiles() -> None:
    ds1 = [((10, 44), "North/North_30_60/N44E010_wgs84")]
    ds2 = [((-74, 7), "North/North_0_29/N07W074_wgs84")]
    ds3 = [((15, -20), "South/S20E015_wgs84")]
    assert list(datasource.srtm_ellip_tiles(10.1, 44.9, 10.1, 44.9)) == ds1
    assert list(datasource.srtm_ellip_tiles(-73.99, 7.056, -73.90, 7.660)) == ds2
    assert list(datasource.srtm_ellip_tiles(15.931, -19.194, 15.329, -19.961)) == ds3
    # the tiles share their edge row and column, so a bound on a whole degree
    # does not reach the tiles that start there
    assert list(datasource.srtm_ellip_tiles(10.1, 44.1, 12.0, 46.0)) == [
        ((10, 44), "North/North_30_60/N44E010_wgs84"),
        ((10, 45), "North/North_30_60/N45E010_wgs84"),
        ((11, 44), "North/North_30_60/N44E011_wgs84"),
        ((11, 45), "North/North_30_60/N45E011_wgs84"),
    ]


def test_prepare_tile() -> None:
    # the SRTM1 products serve plain GeoTIFF tiles that are read with /vsicurl
    spec = datasource.SRTM1_GEOID_SPEC
    source = spec["prepare_tile"](tile_name="N41E012", **spec["prepare_tile_kwargs"])
    assert source == f"{spec['prepare_tile_kwargs']['gdal_source']}/N41E012.tif"

    # the subfolder of the ellipsoidal product is kept in the connection string
    spec = datasource.SRTM1_ELLIP_SPEC
    source = spec["prepare_tile"](
        tile_name="North/North_30_60/N44E010_wgs84",
        **spec["prepare_tile_kwargs"],
    )
    assert source == (
        f"{spec['prepare_tile_kwargs']['gdal_source']}"
        "/North/North_30_60/N44E010_wgs84.tif"
    )

    # MAPZEN overrides the remote extension for the gunzipped tiles
    spec = datasource.MAPZEN_SPEC
    source = spec["prepare_tile"](
        tile_name="N43/N43E013", **spec["prepare_tile_kwargs"]
    )
    assert source == (
        f"{spec['prepare_tile_kwargs']['gdal_source']}/N43/N43E013.hgt.gz"
    )


def test_prepare_tile_member() -> None:
    # the zipped SRTM3 tiles are read in place through /vsizip, member included
    spec = datasource.SRTM3_SPEC
    source = spec["prepare_tile"](tile_name="srtm_39_04", **spec["prepare_tile_kwargs"])
    assert source == (
        f"{spec['prepare_tile_kwargs']['gdal_source']}/srtm_39_04.zip/srtm_39_04.tif"
    )


def test_ensure_tiles(mocker: MockerFixture, tmp_path: Path) -> None:
    spec = datasource.MAPZEN_SPEC
    mock_write = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    cache.ensure_tiles(
        tmp_path,
        [((12, 41), "N41/N41E012")],
        prepare_tile=spec["prepare_tile"],
        **spec["prepare_tile_kwargs"],
    )

    # the gunzipped tile is read in place through the VSI chain: no download
    mock_write.assert_called_once_with(
        f"{spec['prepare_tile_kwargs']['gdal_source']}/N41/N41E012.hgt.gz",
        tmp_path / "spool" / "N41" / "N41E012.tif",
        options=spatial.PREDICTOR2_TILE_GDAL_OPTIONS,
        empty_on_notfound=True,
    )
    assert (tmp_path / "cache" / "N41" / "N41E012.tif").read_bytes() == b"tile"


def test_ensure_tiles_vsi(mocker: MockerFixture, tmp_path: Path) -> None:
    spec = datasource.SRTM1_GEOID_SPEC
    mock_write = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    cache.ensure_tiles(
        tmp_path,
        [((12, 41), "N41E012")],
        prepare_tile=spec["prepare_tile"],
        **spec["prepare_tile_kwargs"],
    )

    # the GeoTIFF tile is read in place through /vsicurl, with no spool file
    mock_write.assert_called_once_with(
        f"{spec['prepare_tile_kwargs']['gdal_source']}/N41E012.tif",
        tmp_path / "spool" / "N41E012.tif",
        options=spatial.PREDICTOR2_TILE_GDAL_OPTIONS,
        empty_on_notfound=True,
    )
    assert (tmp_path / "cache" / "N41E012.tif").read_bytes() == b"tile"
    assert not (tmp_path / "spool" / "N41E012.tif").exists()


def test_ensure_tiles_skips_cached(mocker: MockerFixture, tmp_path: Path) -> None:
    spec = datasource.SRTM1_GEOID_SPEC
    cached = tmp_path / "cache" / "N41E012.tif"
    cached.parent.mkdir(parents=True)
    cached.write_bytes(b"cached")
    mock_write = mocker.patch("elevation.spatial.call_gdal_translate")

    cache.ensure_tiles(
        tmp_path,
        [((12, 41), "N41E012")],
        prepare_tile=spec["prepare_tile"],
        **spec["prepare_tile_kwargs"],
    )

    mock_write.assert_not_called()
    assert cached.read_bytes() == b"cached"


def test_ensure_tiles_remote(mocker: MockerFixture, tmp_path: Path) -> None:
    spec = datasource.GLO_90_SPEC
    mock_write = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )
    # the chunk the Rome bounds of the integration tests fall in
    tiles = list(
        spec["cached_tiles"](12.4, 41.8, 12.4, 41.8, **spec["cached_tiles_kwargs"])
    )
    assert tiles == [((96, 24), "24/96")]

    cache.ensure_tiles(
        tmp_path,
        tiles,
        prepare_tile=spec["prepare_tile"],
        gdal_options=spec["tile_gdal_options"],
        empty_on_notfound=spec["empty_on_notfound"],
        **spec["prepare_tile_kwargs"],
    )

    # a store is read in place: one window per chunk, and the connection
    # string keeps the CRS in the store, so no ``:/dsm`` suffix
    mock_write.assert_called_once_with(
        'vrt://ZARR:"/vsicurl/https://data.earthdatahub.destine.eu'
        '/copernicus-dem/GLO-90-v1.zarr":/dsm?srcwin=230400,57600,2400,2400',
        tmp_path / "spool" / "24/96.tif",
        options=spatial.PREDICTOR3_TILE_GDAL_OPTIONS,
        empty_on_notfound=False,
    )
    assert (tmp_path / "cache" / "24/96.tif").read_bytes() == b"tile"


def test_seed(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    bounds = (13.1, 43.1, 13.9, 43.9)
    spec = datasource.MAPZEN_SPEC
    mock_check_call = mocker.patch("subprocess.check_call")
    mock_write = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    datasource_root, seeded_bounds = datasource.seed(
        cache_dir=root, product="MAPZEN", bounds=bounds
    )

    assert datasource_root == root / "MAPZEN"
    assert seeded_bounds == bounds
    mock_write.assert_called_once_with(
        f"{spec['prepare_tile_kwargs']['gdal_source']}/N43/N43E013.hgt.gz",
        datasource_root / "spool" / "N43" / "N43E013.tif",
        options=f"{spatial.PREDICTOR2_TILE_GDAL_OPTIONS} --config GDAL_DISABLE_READDIR_ON_OPEN EMPTY_DIR",
        empty_on_notfound=True,
    )
    assert mock_check_call.call_args[0][0][0] == "gdalbuildvrt"

    with pytest.raises(RuntimeError):
        datasource.seed(cache_dir=root, bounds=(-180, -90, 180, 90))

    with pytest.raises(TypeError, match="bounds must be supplied"):
        datasource.seed(cache_dir=root)


def test_seed_max_download_tiles_counts_only_downloads(
    mocker: MockerFixture, tmp_path: Path
) -> None:
    root = tmp_path / "root"
    cached = root / "SRTM1_GEOID" / "cache"
    cached.mkdir(parents=True)
    (cached / "N43E013.tif").write_bytes(b"cached")
    (cached / "N43E014.tif").write_bytes(b"cached")
    mocker.patch("elevation.spatial.call_gdal_translate")
    mocker.patch("subprocess.check_call")

    datasource_root, _ = datasource.seed(
        cache_dir=root,
        product="SRTM1_GEOID",
        bounds=(13.1, 43.1, 14.9, 43.9),
        max_download_tiles=1,
    )

    assert datasource_root == root / "SRTM1_GEOID"


def test_seed_remote(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    mock_check_call = mocker.patch("subprocess.check_call")
    mock_write = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    datasource_root, _ = datasource.seed(
        cache_dir=root,
        product="GLO-30",
        bounds=(12.4, 41.8, 12.4 + 100 / 3600, 41.8 + 100 / 3600),
    )

    assert datasource_root == root / "GLO-30"
    # the store is read in place, one window per chunk of the 1 by 0.5 degrees
    # grid, and the tile name mirrors the chunk layout
    mock_write.assert_called_once_with(
        'vrt://ZARR:"/vsicurl/https://data.earthdatahub.destine.eu'
        '/copernicus-dem/GLO-30-v1.zarr":/dsm?srcwin=691200,172800,3600,1800',
        datasource_root / "spool" / "96/192.tif",
        options=f"{spatial.PREDICTOR3_TILE_GDAL_OPTIONS} --config GDAL_DISABLE_READDIR_ON_OPEN EMPTY_DIR",
        empty_on_notfound=False,
    )
    assert (datasource_root / "cache" / "96/192.tif").read_bytes() == b"tile"
    assert mock_check_call.call_args[0][0][0] == "gdalbuildvrt"

    with pytest.raises(RuntimeError):
        datasource.seed(
            cache_dir=root, product="GLO-30", bounds=(0.0, -100.0, 100.0, 0.0)
        )


def test_build_bounds() -> None:
    raw_bounds = (13.1, 43.1, 13.9, 43.9)
    assert datasource.build_bounds(raw_bounds, margin="0") == raw_bounds

    assert datasource.build_bounds(raw_bounds, margin="0.08") == (
        13.02,
        43.02,
        13.98,
        43.98,
    )
    assert datasource.build_bounds(raw_bounds, margin="10%") == (
        13.02,
        43.02,
        13.98,
        43.98,
    )


def test_clip(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    bounds = (13.1, 43.1, 14.9, 44.9)
    output = tmp_path / "out.tif"
    mocker.patch("subprocess.check_call")
    mock_translate = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    datasource.clip(cache_dir=root, bounds=bounds, output=output)

    datasource_root = root / "MAPZEN"
    # the clip is the last call, after the one call per cached tile
    source, destination = mock_translate.call_args.args
    assert source == str(datasource_root / "MAPZEN.vrt")
    assert destination == output
    # the default options are the ones of the cached tiles
    assert mock_translate.call_args.kwargs["options"] == (
        f"{spatial.PREDICTOR2_TILE_GDAL_OPTIONS} -projwin 13.1 44.9 14.9 43.1"
    )


def test_clip_remote(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    bounds = (12.4, 41.8, 12.5, 41.9)
    output = tmp_path / "out.tif"
    mocker.patch("subprocess.check_call")
    mock_translate = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    datasource.clip(cache_dir=root, bounds=bounds, output=output, product="GLO-30")

    assert mock_translate.call_args.kwargs["options"] == (
        f"{spatial.PREDICTOR3_TILE_GDAL_OPTIONS} -projwin 12.4 41.9 12.5 41.8"
    )


def test_clip_gdal_options(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    bounds = (13.1, 43.1, 14.9, 44.9)
    output = tmp_path / "out.tif"
    mocker.patch("subprocess.check_call")
    mock_translate = mocker.patch(
        "elevation.spatial.call_gdal_translate", side_effect=write_ready_tile
    )

    datasource.clip(
        cache_dir=root, bounds=bounds, output=output, gdal_options="-co COMPRESS=LZW"
    )

    # the options given replace the ones of the cached tiles
    assert mock_translate.call_args.kwargs["options"] == (
        "-co COMPRESS=LZW -projwin 13.1 44.9 14.9 43.1"
    )


def test_clip_overviews(tmp_path: Path) -> None:
    root = tmp_path / "root"
    # a 1024x1024 MAPZEN tile already in the cache, so the real GDAL tools run offline
    tile = root / "MAPZEN" / "cache" / "N41" / "N41E012.tif"
    spatial.call_gdal_translate(
        str(Path(__file__).parent / "data" / "reference.tif"),
        tile,
        options="-q -ot Int16 -outsize 1024 1024 -a_srs EPSG:4326 -a_ullr 12 42 13 41",
    )
    bounds = (12.1, 41.1, 12.9, 41.9)
    output = tmp_path / "out.tif"

    datasource.clip(cache_dir=root, bounds=bounds, output=output)

    info = spatial.gdal_json("gdalinfo -json", str(output))
    assert info["metadata"]["IMAGE_STRUCTURE"]["LAYOUT"] == "COG"
    assert "overviews" not in info["bands"][0]

    datasource.clip(cache_dir=root, bounds=bounds, output=output, overviews=True)

    info = spatial.gdal_json("gdalinfo -json", str(output))
    assert info["metadata"]["IMAGE_STRUCTURE"]["LAYOUT"] == "COG"
    assert info["size"] == [820, 820]
    assert [overview["size"] for overview in info["bands"][0]["overviews"]] == [
        [410, 410]
    ]


def test_clean(tmp_path: Path) -> None:
    cache_dir = tmp_path / "root"
    root = cache_dir / "MAPZEN"
    (root / "cache" / "N41").mkdir(parents=True)
    (root / "cache" / "N41" / "empty.tif").write_bytes(b"")
    (root / "cache" / "N41" / "full.tif").write_bytes(b"data")
    (root / "MAPZEN.deadbeef.vrt").write_text("vrt")
    (root / "spool").mkdir()
    (root / "spool" / "N41E012.hgt").write_text("tile")

    datasource.clean(cache_dir=cache_dir)

    assert not (root / "cache" / "N41" / "empty.tif").exists()
    assert (root / "cache" / "N41" / "full.tif").exists()
    assert not (root / "MAPZEN.deadbeef.vrt").exists()
    assert not (root / "spool").exists()


def test_retired_product() -> None:
    assert issubclass(elevation.ProductRetiredError, KeyError)
    with pytest.raises(elevation.ProductRetiredError) as excinfo:
        datasource.info(product="SRTM1")
    assert str(excinfo.value) == elevation.RETIRED_PRODUCTS["SRTM1"]


def test_cache_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    default = tmp_path / "default"
    override = tmp_path / "override"
    argument = tmp_path / "argument"
    monkeypatch.setattr(cache, "CACHE_DIR", default)

    assert f"Product folder: {default.resolve() / 'MAPZEN'}" in datasource.info()

    monkeypatch.setenv("EIO_CACHE_DIR", str(override))
    assert f"Product folder: {override.resolve() / 'MAPZEN'}" in datasource.info()

    report = datasource.info(cache_dir=argument)
    assert f"Product folder: {argument.resolve() / 'MAPZEN'}" in report


def test_info(tmp_path: Path) -> None:
    cache_dir = tmp_path / "root"
    (cache_dir / "MAPZEN" / "cache" / "N41").mkdir(parents=True)
    (cache_dir / "MAPZEN" / "cache" / "N41" / "tile.tif").write_bytes(b"data")

    report = datasource.info(cache_dir=cache_dir)

    assert report.startswith("Product folder: ")
    assert "Tiles count: 1" in report
    assert "\nCache size: " in report


def test_dataset() -> None:
    assert "id: SRTM3\n" in elevation.dataset("SRTM3")
    assert "id: GLO-30\n" in elevation.dataset("GLO-30")
    text = elevation.dataset()
    assert text.count("id: ") == len(elevation.PRODUCTS)
    assert text.endswith("\n")
    assert text.count("\n---\n") == len(elevation.PRODUCTS) - 1
    assert "\n\n---\nid: SRTM1_GEOID\n" in text
    with pytest.raises(KeyError):
        elevation.dataset("BOGUS")
