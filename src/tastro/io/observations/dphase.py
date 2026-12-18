from typing import TYPE_CHECKING
from pathlib import Path
import numpy as np
from ...logging import log
from ... import utils
from ...config import CaseSetup
from tudatpy.dynamics import environment as tenv
from tudatpy.astro import time_representation as ttime
from tudatpy.data_input import tracking_data as tdt


def get_frequency_band_from_string(band_id: str) -> tenv.FrequencyBands:
    _band_id = band_id.lower().replace(" ", "").replace("-", "_")
    frequency_band = getattr(tenv.FrequencyBands, _band_id)
    if TYPE_CHECKING:
        assert isinstance(frequency_band, tenv.FrequencyBands)
    return frequency_band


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


def load_dphase_observations_from_config(
    config: "CaseSetup",
) -> tuple[
    list[tdt.TrackingData],
    list[tdt.TrackingSupplementaryData],
]:

    # Display information
    log.info("Loading closed-loop Doppler observations")

    # Initialize container of observations per station
    tracking_data_collection: list[tdt.TrackingData] = []
    supplementary_data_collection: list[tdt.TrackingSupplementaryData] = []
    # tracking_data_collection: dict[str, list[tdt.TrackingData]] = {}
    # supplementary_data_collection: dict[
    #     str, list[tdt.TrackingSupplementaryData]
    # ] = {}

    # Initialize time scale converter
    time_converter = ttime.default_time_scale_converter()

    # Loop over IFMS files
    for ifms in config.estimation.observations.closed_loop.sources.ifms:

        # Display info
        log.debug(f"IFMS source: {ifms.name}")

        # Ensure IFMS file exists
        if not ifms.exists():
            raise FileNotFoundError(f"IFMS file not found: {ifms}")

        # Extract metadata from file name
        ifms_metadata = get_raw_metadata_from_ifms_file_name(ifms)
        ifms_station = get_station_name_from_ifms_id(
            int(ifms_metadata["station_id"])
        )
        spacecraft_name = get_spacecraft_name_from_ifms_id(
            ifms_metadata["mission_id"]
        )
        frequency_bands = get_frequency_bands_from_ifms_observable_type(
            ifms_metadata["data_type"]
        )

        # Sanity check on spacecraft name
        if spacecraft_name != config.environment.general.spacecraft:
            raise ValueError(
                f"IFMS spacecraft name does not match configuration: {spacecraft_name} vs {config.environment.general.spacecraft}"
            )

        # Extract tracking and supplementary data from current IFMS file
        ifms_contents = tdt.ifms.read_ifms_data(
            ifms_file_names=[str(ifms)],
            spacecraft_name=spacecraft_name,
            ground_station_names=[ifms_station],
            earth_name="Earth",
            apply_tropospheric_correction=False,  # Could toggle based on configuration
            remove_invalid_lines=True,  # Could toggle based on configuration
            frequency_bands=frequency_bands,
            reception_reference_frequency_band=frequency_bands[-1],
            doppler_reference_frequency=0.0,  # I think it must be 0 always
        )
        ifms_tracking = ifms_contents[0][0]
        ifms_supplementary = ifms_contents[1][0]

        # Get Earth-fixed position of ground station
        position_source = config.environment.stations[
            ifms_station
        ].coordinates.available_position
        station_rvec_itrf = utils.get_ground_station_reference_state_itrf(
            station=ifms_station, source=position_source
        )[:3]

        # If epochs are in UTC, transform to TDB
        ifms_time_scale = ifms_tracking.time_scale
        match ifms_tracking.time_scale:
            case "UTC":
                ifms_epochs_tdb = [
                    time_converter.convert_time_object(
                        ttime.TimeScales.utc_scale,
                        ttime.TimeScales.tdb_scale,
                        epoch,
                        station_rvec_itrf,
                    )
                    # epoch
                    for epoch in ifms_tracking.epochs
                ]
                ifms_time_scale = "TDB"
            case _:
                raise ValueError(
                    f"Unexpected time scale when loading observations from IFMS: {ifms.name}"
                )

        # Create updated TrackingData object
        updated_ifms_tracking = tdt.TrackingData(
            ifms_tracking.observable_type,
            ifms_tracking.link_ends,
            ifms_tracking.observations,
            ifms_epochs_tdb,
            ifms_tracking.reference_link_end,
            ifms_time_scale,
            ifms_tracking.weighing_scheme,
        )

        # # Add station to containers if not present
        # if ifms_station not in tracking_data_collection:
        #     tracking_data_collection[ifms_station] = []
        #     supplementary_data_collection[ifms_station] = []

        # Add tracking information to containers
        tracking_data_collection.append(updated_ifms_tracking)
        supplementary_data_collection.append(ifms_supplementary)

    # Loop over ODF files
    for odf_data in config.estimation.observations.closed_loop.sources.odf:

        # Display information
        log.debug(f"ODF source: {odf_data.path.name} - {odf_data.station}")

        # Load tracking and supplementary data from ODF file
        odf_contents = tdt.odf.read_odf_data(
            odf_file_names=[str(odf_data.path)],
            spacecraft_name=config.environment.general.spacecraft,
            earth_name="Earth",
        )
        odf_tracking = odf_contents[0][0]
        odf_supplementary = odf_contents[1][0]

        # Get Earth-fixed position of ground station
        odf_station = odf_data.station
        position_source = config.environment.stations[
            odf_station
        ].coordinates.available_position
        station_rvec_itrf = utils.get_ground_station_reference_state_itrf(
            station=odf_station, source=position_source
        )[:3]

        # Get TDB time tags
        odf_time_scale = odf_tracking.time_scale
        match odf_tracking.time_scale:
            case "UTC":
                odf_epochs = [
                    time_converter.convert_time_object(
                        ttime.TimeScales.utc_scale,
                        ttime.TimeScales.tdb_scale,
                        epoch,
                        station_rvec_itrf,
                    )
                    for epoch in odf_tracking.epochs
                ]
                odf_time_scale = "TDB"
            case _:
                raise ValueError(
                    f"Unexpected time scale when loading observations from ODF: {odf_tracking.time_scale}"
                )

        # Load reference frequency
        reference_frequency = np.longdouble(
            odf_tracking.get_ancillary_settings_double()[
                "DSN Doppler reference frequency"
            ]
        )

        # Compute turnaround ratio
        odf_frequency_bands: list[tenv.FrequencyBands] = [
            get_frequency_band_from_string(band_id)
            for band_id in odf_tracking.get_ancillary_settings_string_vector()[
                "frequency bands"
            ]
        ]
        turnaround_ratio = np.longdouble(
            tenv.dsn_default_turnaround_ratios(*odf_frequency_bands)
        )

        # Compute value of Doppler observable
        log.warning("Assuming ODF is in ESTRACK format")
        observables = [
            turnaround_ratio * reference_frequency - value
            for value in odf_tracking.observations
        ]

        # Discard file if it does not contain observations
        if len(observables) == 0:
            log.debug(
                f"No data from {odf_data.station} in {odf_data.path.name}"
            )
            continue

        # Create new TrackingData object with actual observables
        updated_odf_tracking = tdt.TrackingData(
            odf_tracking.observable_type,
            odf_tracking.link_ends,
            observables,
            odf_epochs,
            odf_tracking.reference_link_end,
            odf_time_scale,
            odf_tracking.weighing_scheme,
        )

        # # Add station to containers if not present
        # if odf_data.station not in tracking_data_collection:
        #     tracking_data_collection[odf_data.station] = []
        #     supplementary_data_collection[odf_data.station] = []

        # Add tracking information to containers
        tracking_data_collection.append(updated_odf_tracking)
        supplementary_data_collection.append(odf_supplementary)

    # Return tracking and supplementary data
    return tracking_data_collection, supplementary_data_collection
