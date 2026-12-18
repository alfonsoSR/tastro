import numpy as np
from tudatpy.dynamics.environment_setup import ground_station as tgss
from .logging import log
from tudatpy.dynamics import environment as tenv
from typing import TYPE_CHECKING


def get_frequency_band_from_string(band_id: str) -> tenv.FrequencyBands:
    _band_id = band_id.lower().replace(" ", "").replace("-", "_")
    frequency_band = getattr(tenv.FrequencyBands, _band_id)
    if TYPE_CHECKING:
        assert isinstance(frequency_band, tenv.FrequencyBands)
    return frequency_band


def get_id_from_station_name(station_name: str) -> int:

    upper_name = station_name.upper()
    match upper_name:
        case "NWNORCIA":
            return 32
        case "CEBREROS":
            return 62
        case "MALARGUE":
            return 84
        case _:
            if "DSS-" in upper_name:
                return int(upper_name.split("-")[-1])
            elif "DSS" in upper_name:
                return int(upper_name[3:])
            else:
                raise ValueError(f"Invalid station name: {station_name}")


def get_ground_station_reference_state_itrf(
    station: str, source: str = "approximated_dsn"
) -> np.ndarray:

    # Get reference state for station
    match source:

        case "from_glo":

            log.debug("Station coordinates from glo")

            xpos = tgss.get_vlbi_station_positions()[station]
            xvel = tgss.get_vlbi_station_velocities()[station]
            xvel /= 1000.0 * 365.0 * 86400.0
            return np.array([*xpos, *xvel])

        case "approximated_dsn":

            log.debug("Approximated station coordinates")

            xpos = tgss.get_approximate_dsn_ground_station_positions()[station]
            xvel = np.zeros(3)
            return np.array([*xpos, *xvel])

        case _:
            raise NotImplementedError(
                f"Invalid type of available position: {source}"
            )
