from ...core import SetupBase


class EstimationSettingsSetup(SetupBase):

    present: bool = False
    reintegrate_equations_on_first_iteration: bool = True
    reintegrate_variational_equations: bool = True
    save_design_matrix: bool = True
    print_output_to_terminal: bool = True
    save_residuals_and_parameters_per_iteration: bool = True
    save_state_history_per_iteration: bool = True
    limit_condition_number_for_warning: float = 1e8
    condition_number_warning_each_iteration: bool = True
    save_variational_results_per_iteration: bool = True
