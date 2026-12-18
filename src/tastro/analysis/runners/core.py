from pathlib import Path
from ...config import CaseSetup
from tudatpy.data_input.environment_data import spice
from tudatpy.estimation import (
    estimation_analysis as testa,
    observations as tobs,
)
from tudatpy.estimation.observations_setup import (
    observations_simulation_settings as tosim,
)
from ...environment import EnvironmentGenerator
from ... import estimation
from ...propagation import (
    translational_propagator_settings_from_config,
    propagate_translational_dynamics,
)
from ...logging import log, log_to_file
from typing import Callable, Literal
import multiprocessing as mp
from ...io import EstimationResults, load_kernel_list, PrefitResults


class ExecutionManager:
    """Runs the same task for several source directories, in parallel when
    there is more than one

    :param source_dirs: Directories containing configuration and results
    """

    def __init__(self, source_dirs: list[Path]) -> None:

        # Save source directories
        self.source_dirs: list[Path] = source_dirs

        return None

    def concurrent_execution(self, function: Callable) -> None:

        if len(self.source_dirs) > 1:
            with mp.Pool() as pool:
                pool.map(function, self.source_dirs)
        else:
            function(self.source_dirs[0])

        return None


@log_to_file("tpropagator.log")
def propagation_from_source_directory(source_dir: Path) -> None:
    """Propagate trajectory from configuration in source directory"""

    # Define paths to configuration file and metakernel
    config_path: Path = source_dir / "configuration.yaml"
    metak_path: Path = source_dir / "metak.tm"

    # Load configuration
    config = CaseSetup.from_config_file(config_path)
    config.perform_propagation = True

    try:

        # Load SPICE kernels in configuration file
        load_kernel_list(config, metak_path)
        # for kernel in config.environment.general.spice_kernels:
        #     log.debug(f"Loading kernel: {kernel}")
        #     spice.load_kernel(str(kernel))

        # log.fatal(spice.get_total_count_of_kernels_loaded())

        # # Load contents of metakernel
        # spice.load_kernel(str(metak_path))

        # Create system of bodies
        __environment_generator = EnvironmentGenerator(config)
        system_of_bodies = __environment_generator.generate_system_of_bodies()
        system_of_bodies = __environment_generator.update_system_of_bodies(
            system_of_bodies
        )

        # Define propagator settings
        propagator_settings = translational_propagator_settings_from_config(
            config=config,
            bodies=system_of_bodies,
        )

        # Propagate translational dynamics
        propagation_results = propagate_translational_dynamics(
            bodies=system_of_bodies,
            propagator=propagator_settings,
            config=config,
        )

        # Save output to file
        propagation_results.save_to_file(source_dir / "results.pkl")

    finally:
        # Clear kernel pool
        spice.clear_kernels()

    return None


def estimation_or_prefit_analysis_from_source_directory(
    source_dir: Path, analysis: Literal["estimation", "prefit"]
) -> None:

    # Define paths to configuration and metakernel (backwards compatibility)
    config_path: Path = source_dir / "configuration.yaml"
    metak_path: Path = source_dir / "metak.tm"

    # Load configuration
    config = CaseSetup.from_config_file(config_path)
    config.perform_estimation = True

    try:
        # Load spice kernels
        load_kernel_list(config, metak_path)

        # Ensure vehicle has ephemerides (prefit)
        if analysis == "prefit":
            vehicle_name = config.environment.general.spacecraft
            vehicle_config = config.environment.vehicles[vehicle_name]
            if not vehicle_config.ephemerides.present:
                log.warning(f"Forcing {vehicle_name} to have ephemerides")
                vehicle_config.ephemerides.present = True

        # Create settings generators and managers
        environment_generator = EnvironmentGenerator(config)
        estimation_manager = estimation.EstimationManager(config)

        # Create system of bodies
        bodies = environment_generator.generate_system_of_bodies()
        bodies = environment_generator.update_system_of_bodies(bodies)

        # Create observation collection
        observations = estimation_manager.observation_collection(bodies)
        if analysis == "estimation":
            # Filter observations based on pre-fit residuals
            observations = estimation_manager.apply_residual_based_filtering(
                observations
            )

        # Define observation models
        observation_models = estimation_manager.observation_models(observations)

        # Pre-fit analysis
        if analysis == "prefit":

            # Simulate observations
            log.info("Simulating observations")
            observation_simulator = tosim.create_observation_simulators(
                observation_settings=observation_models,
                bodies=bodies,
            )

            # Calculate pre-fit residuals
            log.info("Calculating pre-fit residuals")
            tobs.compute_residuals_and_dependent_variables(
                observation_collection=observations,
                observation_simulators=observation_simulator,
                bodies=bodies,
            )

            # Save output to file
            log.info(f"Saving results of pre-fit analysis")
            prefit_results = PrefitResults.from_observation_collection(
                observations
            )
            prefit_results.save_to_file(source_dir / "prefit_results.pkl")

        # Estimation analysis
        elif analysis == "estimation":

            # Define propagator settings
            propagator_settings = translational_propagator_settings_from_config(
                config=config,
                bodies=bodies,
            )

            # Define parameters to estimate
            parameters = estimation_manager.parameters_to_estimate(
                propagator=propagator_settings,
                bodies=bodies,
                observations=observations,
            )

            # Define input for estimation
            estimation_input = estimation_manager.estimation_input(observations)

            # Initialize estimator
            log.info("Initializing estimator")
            estimator = testa.Estimator(
                bodies=bodies,
                estimated_parameters=parameters,
                observation_settings=observation_models,
                propagator_settings=propagator_settings,
                integrate_on_creation=config.estimation.estimator.integrate_on_estimator_creation,
            )

            # Perform the estimation
            log.info("Performing estimation")
            estimation_output = estimator.perform_estimation(estimation_input)

            # Save output of estimation
            log.info("Saving estimation results")
            estimation_results = (
                EstimationResults.from_estimator_output_and_observations(
                    estimator=estimator,
                    estimation_output=estimation_output,
                    observations=observations,
                    config=config,
                )
            )
            estimation_results.save_to_file(source_dir / "estimation.pkl")
        else:
            raise ValueError(f"Invalid analysis type: {analysis}")

    finally:
        spice.clear_kernels()

    return None


@log_to_file("testimator.log")
def estimation_from_source_directory(source_dir: Path) -> None:
    return estimation_or_prefit_analysis_from_source_directory(
        source_dir, "estimation"
    )


@log_to_file("tprefit.log")
def prefit_analysis_from_source_directory(source_dir: Path) -> None:
    return estimation_or_prefit_analysis_from_source_directory(
        source_dir, "prefit"
    )


def covariance_analysis_from_source_directory(source_dir: Path) -> None:

    # Load estimation results
    estimation = EstimationResults.from_file(source_dir / "estimation.pkl")

    # Load configuration
    config = CaseSetup.from_config_file(source_dir / "configuration.yaml")
    config.perform_estimation = True

    try:
        spice.load_kernel(str(source_dir / "metak.tm"))

    finally:
        spice.clear_kernels()

    return None
