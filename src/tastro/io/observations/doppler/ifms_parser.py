from pathlib import Path


def get_raw_metadata_from_ifms_file_name(ifms_file: Path) -> dict[str, str]:

    # Extract metadata from file name
    filename_components: dict[str, str] = {
        "mission_id": ifms_file.stem[0],
        "station_id": ifms_file.stem[1:3],
        "data_source_id": ifms_file.stem[3:7],
        "data_level": ifms_file.stem[7:10],
        "data_type": ifms_file.stem[11:14],
        "ref_epoch": ifms_file.stem[15:24],
        "version": ifms_file.stem[25:],
    }

    return filename_components


def get_station_name_from_ifms_id(station_ifms_id: int) -> str:

    match station_ifms_id:
        case 32:
            station_name = "NWNORCIA"
        case _:
            raise ValueError(f"Invalid IFMS station ID: {station_ifms_id}")

    return station_name


def get_spacecraft_name_from_ifms_id(spacecraft_ifms_id: str) -> str:

    match spacecraft_ifms_id:
        case "M":
            spacecraft_name = "MEX"
        case _:
            raise ValueError(
                f"Invalid IFMS spacecraft ID: {spacecraft_ifms_id}"
            )

    return spacecraft_name


def get_frequency_bands_from_ifms_observable_type(
    observable_ifms_id: str,
) -> list[str]:

    match observable_ifms_id:
        case "D2X":
            frequency_bands = ["X-band", "X-band"]
        case "D2S":
            frequency_bands = ["S-band", "S-band"]
        case _:
            raise ValueError(
                f"Invalid IFMS observable type ID: {observable_ifms_id}"
            )

    return frequency_bands
