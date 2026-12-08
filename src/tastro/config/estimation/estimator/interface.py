from ...core import SetupBase

from .convergence import EstimatorConvergenceSetup
from .settings import EstimationSettingsSetup


class EstimatorSetup(SetupBase):

    convergence_checker: EstimatorConvergenceSetup
    estimation_settings: EstimationSettingsSetup
    integrate_on_estimator_creation: bool = True
    present: bool = False
