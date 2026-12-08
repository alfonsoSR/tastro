from ...core import SetupBase


class EstimatorConvergenceSetup(SetupBase):

    maximum_iterations: int = 5
    minimum_residual_change: float = 0.0
    minimum_residual: float = 1e-20
    number_of_iterations_without_improvement: int = 2
    present: bool = False
