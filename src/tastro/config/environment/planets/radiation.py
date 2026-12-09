from ...core import SetupBase


class Lemoine1992RadiationSourceSetup(SetupBase):

    consider_albedo: bool
    consider_thermal_emission: bool
    solar_longitude: float
    number_of_panels_per_ring: list[int]
    occulting_bodies: list[str]
    present: bool = False


class DirectRadiationSourceSetup(SetupBase):

    luminosity: float


class PlanetRadiationSourceSetup(SetupBase):

    present: bool
    model: str
    direct_setup: DirectRadiationSourceSetup
    lemoine_mars_setup: Lemoine1992RadiationSourceSetup
