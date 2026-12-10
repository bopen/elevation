#
# Copyright (c) 2016-2026 B-Open Solutions srl - https://bopen.eu
#

from pathlib import Path

import click.testing
import pytest
from pytest_mock import MockerFixture

import elevation
from elevation import __main__


def test_eio_version() -> None:
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["--version"])
    assert not result.exception
    assert "eio, version" in result.output


def test_eio_help_command_order() -> None:
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["--help"])
    assert not result.exception
    lines = result.output.partition("Commands:")[2].splitlines()
    commands = [line.split()[0] for line in lines if line.strip()]
    expected = ["selfcheck", "info", "dataset", "seed", "clip", "clean", "distclean"]
    assert commands == expected


def test_eio_selfcheck(mocker: MockerFixture) -> None:
    runner = click.testing.CliRunner()
    mock_check_output = mocker.patch("subprocess.check_output")
    result = runner.invoke(__main__.app, ["selfcheck"])
    assert not result.exception
    assert mock_check_output.call_count == len(elevation.TOOLS)


def test_eio_selfcheck_verbose(mocker: MockerFixture) -> None:
    runner = click.testing.CliRunner()
    mock_check_output = mocker.patch("subprocess.check_output")
    result = runner.invoke(__main__.app, ["selfcheck", "--verbose"])
    assert not result.exception
    assert mock_check_output.call_count == len(elevation.TOOLS)
    for tool_name, _ in elevation.TOOLS:
        assert f"Checking {tool_name!r} ..." in result.output


def test_eio_dataset() -> None:
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["dataset"])
    assert not result.exception
    for dataset in elevation.PRODUCTS:
        assert f"id: {dataset}\n" in result.output


def test_eio_dataset_one() -> None:
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["dataset", "SRTM3"])
    assert not result.exception
    assert result.output.count("id: ") == 1
    assert "id: SRTM3\n" in result.output


def test_eio_dataset_invalid() -> None:
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["dataset", "BOGUS"])
    assert result.exit_code == 2


def test_parent_params_reach_subcommand(tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    result = runner.invoke(
        __main__.app, ["--product", "SRTM3", "--cache_dir", str(root), "info"]
    )
    assert not result.exception
    assert f"Product folder: {root / 'SRTM3'}" in result.output


def test_invalid_product() -> None:
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["--product", "BOGUS", "info"])
    assert result.exit_code == 2


def test_retired_product(tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    result = runner.invoke(
        __main__.app, ["--product", "SRTM1", "--cache_dir", str(root), "info"]
    )
    assert result.exit_code == 2
    assert not root.exists()


def test_eio_info(tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, f"--cache_dir {root!s} info".split())
    assert not result.exception
    assert f"Product folder: {root / 'MAPZEN'}" in result.output


def test_eio_seed(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    options = f"--cache_dir {root!s} seed --bounds 12.5 42 12.5 42"
    mock_check_call = mocker.patch("subprocess.check_call")
    mocker.patch("elevation.spatial.call_gdal_translate")
    result = runner.invoke(__main__.app, options.split())
    assert not result.exception
    assert mock_check_call.call_count == 1
    assert mock_check_call.call_args[0][0][0] == "gdalbuildvrt"


def test_eio_seed_margin(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    mock_seed = mocker.patch("elevation.seed")
    result = runner.invoke(
        __main__.app,
        f"--cache_dir {root!s} seed --bounds 12.5 42 12.5 42 -m 1".split(),
    )
    assert not result.exception
    assert mock_seed.call_args.kwargs["margin"] == "1"


def test_eio_seed_max_download_tiles(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    mock_seed = mocker.patch("elevation.seed")
    options = (
        f"--cache_dir {root!s} seed --bounds 12.5 42 12.5 42 --max_download_tiles 3"
    )
    result = runner.invoke(__main__.app, options.split())
    assert not result.exception
    assert mock_seed.call_args.kwargs["max_download_tiles"] == 3


def test_eio_clip(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    options = f"--cache_dir {root!s} clip --bounds 12.5 42 12.5 42"
    mock_check_call = mocker.patch("subprocess.check_call")
    mock_translate = mocker.patch("elevation.spatial.call_gdal_translate")
    result = runner.invoke(__main__.app, options.split())
    assert not result.exception
    assert mock_check_call.call_count == 1
    assert mock_translate.call_count == 1
    assert "-co PREDICTOR=2" in mock_translate.call_args.kwargs["options"]

    mock_check_call = mocker.patch("subprocess.check_call")
    result = runner.invoke(__main__.app, ["clip"])
    assert result.exception
    assert mock_check_call.call_count == 0

    mock_check_call = mocker.patch("subprocess.check_call")
    result = runner.invoke(__main__.app, ["clip", "--reference", "."])
    assert result.exception
    assert mock_check_call.call_count == 0


def test_eio_clip_gdal_options(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    mocker.patch("subprocess.check_call")
    mock_translate = mocker.patch("elevation.spatial.call_gdal_translate")

    result = runner.invoke(
        __main__.app,
        [
            "--cache_dir",
            str(root),
            "clip",
            "--bounds",
            "12.5",
            "42",
            "12.5",
            "42",
            "--gdal-options",
            "-co COMPRESS=LZW",
        ],
    )

    assert not result.exception
    assert "COMPRESS=LZW" in mock_translate.call_args.kwargs["options"]


def test_eio_clip_max_download_tiles(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    mock_clip = mocker.patch("elevation.clip")
    options = (
        f"--cache_dir {root!s} clip --bounds 12.5 42 12.5 42 --max_download_tiles 3"
    )
    result = runner.invoke(__main__.app, options.split())
    assert not result.exception
    assert mock_clip.call_args.kwargs["max_download_tiles"] == 3


def test_eio_clip_overviews(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    mock_clip = mocker.patch("elevation.clip")
    options = f"--cache_dir {root!s} clip --bounds 12.5 42 12.5 42"

    result = runner.invoke(__main__.app, options.split())
    assert not result.exception
    assert mock_clip.call_args.kwargs["overviews"] is False

    result = runner.invoke(__main__.app, [*options.split(), "--overviews"])
    assert not result.exception
    assert mock_clip.call_args.kwargs["overviews"] is True

    result = runner.invoke(
        __main__.app, options.split(), env={"EIO_CLIP_OVERVIEWS": "1"}
    )
    assert not result.exception
    assert mock_clip.call_args.kwargs["overviews"] is True


def test_eio_clean(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "MAPZEN" / "spool").mkdir(parents=True)
    (root / "MAPZEN" / "spool" / "stale.hgt").write_text("stale")
    runner = click.testing.CliRunner()

    result = runner.invoke(__main__.app, f"--cache_dir {root!s} clean".split())

    assert not result.exception
    assert not (root / "MAPZEN" / "spool").exists()


def test_eio_distclean(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "MAPZEN" / "cache").mkdir(parents=True)
    (root / "MAPZEN" / "cache" / "tile.tif").write_bytes(b"data")
    runner = click.testing.CliRunner()

    result = runner.invoke(__main__.app, f"--cache_dir {root!s} distclean".split())

    assert not result.exception
    assert not (root / "MAPZEN" / "cache").exists()


def test_eio(mocker: MockerFixture, tmp_path: Path) -> None:
    root = tmp_path / "root"
    runner = click.testing.CliRunner()
    options = f"--cache_dir {root!s} seed --bounds 12.5 42 12.5 42"
    mock_check_call = mocker.patch("subprocess.check_call")
    mocker.patch("elevation.spatial.call_gdal_translate")
    result = runner.invoke(__main__.app, options.split())
    assert not result.exception
    assert mock_check_call.call_count == 1


def test_eio_cache_dir_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = tmp_path / "root"
    monkeypatch.setenv("EIO_CACHE_DIR", str(root))
    runner = click.testing.CliRunner()
    result = runner.invoke(__main__.app, ["info"])
    assert not result.exception
    assert f"Product folder: {root / 'MAPZEN'}" in result.output
