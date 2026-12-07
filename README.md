# Tastro

A configuration & post-processing interface for tudatpy

## Installation

1. Install tudatpy (with MCD support): [See instructions here](https://github.com/tudat-team/tudatpy)

2. Activate the tudatpy conda environment

### Option A: Installing from GitHub

`pip3 install git+https://github.com/alfonsoSR/tastro.git`

### Option B: Installing from source

```
git clone https://github.com/alfonsoSR/tastro
cd tastro
pip3 install -e ".[dev]"
```

### Uninstalling

```
pip3 uninstall tastro
```

That's it for the installation. Now have a look at the setup section :)

## Setup

All the functionality in `tastro` is implemented around `configuration.yaml` files. Among much more information, these files specify paths to resources that are needed for the analyses (e.g. SPICE kernels, tropospheric files, observation files...). In a configuration file, these paths are specified relative to pseduo environment variables defined in an *internal configuration file*: `.tastro.toml`. A template for this file is shown below. Please, have a look at `config/.tastro.toml` for the most up to date version of this template.

```toml
[metadata]
VERSION = "1.0.0"

[paths]
KERNELS = "<path-to-dir-with-kernels>"
RESOURCES = "<path-to-dir-with-resources>"
OBSERVATIONS = "<path-to-dir-with-observations>"
```

When running a `tastro` command, the program will first look for an internal configuration file in the current directory. If not found, the program will look for one in `$HOME`. If not found, an error is raised requesting the user to create one. Once the `.tastro.toml` file has been found, the program will go through the configuration file and expand all occurences of `$TASTRO_KERNELS` with the corresponding path in `.tastro.toml`. Same for the remaining two variables.

If you have arrived here through me, I have probably shared with you a zip file with resources named `tastro-resources`. In that case, you can uncompress that ZIP and then modify your `.tastro.toml` file as follows:

```toml
[metadata]
VERSION = "1.0.0"

[paths]
KERNELS = "<path-to-tastro-resources>/kernels"
RESOURCES = "<path-to-tastro-resources>"
OBSERVATIONS = "<path-to-tastro-resources>/observations"
```

A final remark: specifying your resources with absolute paths in the configuration files is also possible. Do this at your own risk, as it will make your work more difficult to share with others.

That's all about the setup! Have a look at the *usage* section for a quick tutorial on running analyses and inspecting results with `tastro`.

## Usage

Tastro has a command line interface, `tastro`, that you can use to perform analyses, inspect their outcomes and perform comparisons between them. You can get an overview of these options by running this command after having activated your conda environment

```shell
tastro -h
```

The starting point for any analysis is to define a configuration file and put it in a directory. Let's consider that you have this structure: `current-analysis/configuration.yaml`. You can start by propagating the trajectory with this command:

```shell
tastro run propagation current-analysis
```

This will create a `current-analysis/tpropagator.log` file with logs from the propagation, which will also be printed to stdout while the program is running. Once the propagation has finished, the results will be saved in `current-analysis/results.pkl`. You can now check how the propagated trajectory compares to the reference ephemerides you used to initialize the state of the spacecraft with the following command:

```shell
tastro plot state-residuals -f rsw -t pp -r pe current-analysis
```

This will generate a plot of the difference between the propagated trajectory (`-t pp`) and the ephemerides (`-r pe`) in the RSW frame (`-f rsw`) of the ephemerides. You can explore other options to customize and save the figure running

```shell
tastro plot state-residuals -h
```

The interfaces to run a pre-fit analysis or an estimation are equivalent. You can do that with the following commands:

```shell
tastro run prefit current-analysis
tastro run estimation current-analysis
```

Note that you cannot customize the behavior of these analyses through command line arguments because this is completely defined by the content of the configuration file. This decision is meant to ensure that the analyses are fully reproducible from their configuration.

As with the propagation, `tastro run <prefit/estimation>` will generate a `current-analysis/<tprefit/testimator>.log` file with the logs of the analysis, and the outputs will be saved to `current-analysis/<prefit_results/estimation>.pkl`. You can now plot the pre-fit and post-fit residuals (assuming it is a Doppler-based estimation) with the following command:

```
tastro plot doppler-residuals current-analysis
```

You can inspect the values and formal errors of the estimated parameters with

```
tastro show estimated-parameters --formal-errors current-analysis
```

Or you could check the correlations between them with

```
tastro plot correlation current-analysis
```

There are some other types of plots you can create, and most commands have options to let you tune their behavior. All commands have a `--help` flag: use it to find out more about their options and what they can do.

And that's more or less it! Have fun with the library, and feel free to open an issue if you have any suggestions :)
