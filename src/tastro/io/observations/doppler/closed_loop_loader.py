from tastro.config import CaseSetup
from ..common import RawObservationRecord
import numpy as np
from typing import TYPE_CHECKING
from tudatpy.astro import time_representation as ttime
from ....logging import log
from .ifms_parser import (
    get_station_name_from_ifms_id,
    get_raw_metadata_from_ifms_file_name,
    get_frequency_bands_from_ifms_observable_type,
    get_spacecraft_name_from_ifms_id,
)
from tudatpy import data as tdata
from tudatpy.data_input import tracking_data as tdt
from tudatpy.dynamics import environment as tenv
from .... import utils

if TYPE_CHECKING:
    from ....config import CaseSetup


class ClosedLoopDopplerObservationRecord(RawObservationRecord):

    @classmethod
    def from_observation_history(
        cls, observation_history: dict[ttime.Time, float]
    ) -> "ClosedLoopDopplerObservationRecord":

        epochs = np.array(list(observation_history.keys()))
        observations = np.array(list(observation_history.values()))

        return ClosedLoopDopplerObservationRecord(epochs, observations)


def load_closed_loop_doppler_observations_from_config(
    config: "CaseSetup",
) -> "dict[str, ClosedLoopDopplerObservationRecord]":

    # Display information
    log.info("Loading closed-loop Doppler observations")

    # Initialize container of observations per station
    observations_per_station: dict[str, dict[ttime.Time, float]] = {}

    # Loop over IFMS files
    for ifms in config.estimation.observations.closed_loop.sources.ifms:

        # Display info
        log.debug(f"IFMS source: {ifms.name}")

        # Ensure IFMS file exists
        if not ifms.exists():
            raise FileNotFoundError(f"IFMS file not found: {ifms}")

        # Extract metadata from file name
        ifms_metadata = get_raw_metadata_from_ifms_file_name(ifms)
        station_name = get_station_name_from_ifms_id(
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
        current_tracking_data, current_supplementary_data = (
            tdt.ifms.read_ifms_data(
                ifms_file_names=[str(ifms)],
                spacecraft_name=spacecraft_name,
                ground_station_names=[station_name],
                earth_name="Earth",
                apply_tropospheric_correction=False,  # Could toggle based on configuration
                remove_invalid_lines=True,  # Could toggle based on configuration
                frequency_bands=frequency_bands,
                reception_reference_frequency_band=frequency_bands[-1],
                doppler_reference_frequency=0.0,  # I think it must be 0 always
            )
        )

        # Get Earth-fixed position of ground station
        position_source = config.environment.stations[
            station_name
        ].coordinates.available_position
        station_rvec_itrf = utils.get_ground_station_reference_state_itrf(
            station=station_name, source=position_source
        )[:3]

        # If epochs are in UTC, transform to TDB
        current_epochs = current_tracking_data[0].epochs
        if current_tracking_data[0].time_scale == "UTC":
            time_converter = ttime.default_time_scale_converter()
            current_epochs = [
                time_converter.convert_time_object(
                    ttime.TimeScales.utc_scale,
                    ttime.TimeScales.tdb_scale,
                    epoch,
                    station_rvec_itrf,
                )
                # epoch
                for epoch in current_tracking_data[0].epochs
            ]

        # Pack epochs and observations into dictionary
        # Compatibility with previous implementation
        __observations = [
            value_array[0]
            for value_array in current_tracking_data[0].observations
        ]
        observations = dict(zip(current_epochs, __observations))

        # Identify station and update container
        if station_name not in observations_per_station:
            observations_per_station[station_name] = observations
        else:
            observations_per_station[station_name].update(observations)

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
        station_name = odf_data.station
        position_source = config.environment.stations[
            station_name
        ].coordinates.available_position
        station_rvec_itrf = utils.get_ground_station_reference_state_itrf(
            station=station_name, source=position_source
        )[:3]

        # Get TDB time tags
        match odf_tracking.time_scale:
            case "UTC":
                time_converter = ttime.default_time_scale_converter()
                epochs_tdb = [
                    time_converter.convert_time_object(
                        ttime.TimeScales.utc_scale,
                        ttime.TimeScales.tdb_scale,
                        epoch,
                        station_rvec_itrf,
                    )
                    for epoch in odf_tracking.epochs
                ]
            case _:
                raise ValueError(
                    f"Unexpected time scale when loading observations from ODF: {odf_tracking.time_scale}"
                )

        # Load dphase values
        dphase_values = np.array(
            [value[0] for value in odf_tracking.observations]
        )

        # Load reference frequency
        reference_frequency = np.longdouble(
            odf_tracking.get_ancillary_settings_double()[
                "DSN Doppler reference frequency"
            ]
        )

        # Compute turnaround ratio
        odf_frequency_bands: list[tenv.FrequencyBands] = [
            utils.get_frequency_band_from_string(band_id)
            for band_id in odf_tracking.get_ancillary_settings_string_vector()[
                "frequency bands"
            ]
        ]
        turnaround_ratio = np.longdouble(
            tenv.dsn_default_turnaround_ratios(*odf_frequency_bands)
        )

        # Compute value of Doppler observable
        log.warning("Assuming ODF is in ESTRACK format")
        observables = turnaround_ratio * reference_frequency - dphase_values

        # Pack observations and epochs
        observations = dict(zip(epochs_tdb, observables))

        # Do not update container if no observations were loaded
        if len(observations) == 0:
            log.debug(f"No data from {station_name} in {odf_data.path.name}")
            continue

        # Update container
        if station_name not in observations_per_station:
            observations_per_station[station_name] = observations
        else:
            observations_per_station[station_name].update(observations)

    # Pack observations into data structures and return
    return {
        station: ClosedLoopDopplerObservationRecord.from_observation_history(
            history
        )
        for station, history in observations_per_station.items()
    }
