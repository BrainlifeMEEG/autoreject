<h1 align="center">Automated Cleaning of MEG/EEG Epochs with Autoreject</h1>

<p align="center">
  Cleans epoched MEG/EEG data with autoreject, either repairing bad channels and dropping bad epochs (local thresholds) or dropping epochs above learned global thresholds, and outputs the cleaned epochs, QC figures and an HTML report.
</p>

<p align="center">
  <a href="https://github.com/brainlife/abcd-spec"><img src="https://img.shields.io/badge/ABCD_Spec-v1.1-green.svg" alt="ABCD Spec v1.1"></a>
  <a href="https://doi.org/10.25663/brainlife.app.954"><img src="https://img.shields.io/badge/Brainlife-brainlife.app.954-blue.svg" alt="Run on brainlife.io"></a>
  <a href="license.txt"><img src="https://img.shields.io/badge/License-AGPL--3.0-lightgrey.svg" alt="License"></a>
</p>

## At a glance

<!-- brainlife-app:begin (generated from the App manifest; edit the manifest, not this block) -->

> **Cleans epoched MEG/EEG data with autoreject, either repairing bad channels and dropping bad epochs (local thresholds) or dropping epochs above learned global thresholds, and outputs the cleaned epochs, QC figures and an HTML report.**

With `method` `local` (default), fits `autoreject.AutoReject` on MNE-Python epochs with candidate `n_interpolate` and `consensus` values (cross-validated, Bayesian optimization or random search) and applies it, interpolating repairable channels within epochs and dropping epochs with too many bad channels. With `method` `global`, learns one peak-to-peak threshold per channel type with `autoreject.get_rejection_threshold` (EOG included, so blink epochs are dropped) and drops every epoch that exceeds one, optionally judging only a time window (`reject_tmin`/`reject_tmax`); nothing is interpolated. It writes the cleaned epochs, a reject-log figure, before/after figures, a summary text file, an MNE HTML report and `product.json`. Use it after epoching as an automated alternative to fixed peak-to-peak rejection. The local method needs epochs with sensor positions (for interpolation) and can take hours on large datasets; the global method is fast.

| | |
|---|---|
| **Inputs** | `neuro/meeg/mne/epochs` |
| **Outputs** | `neuro/meeg/mne/epochs` · `report/html` |
| **Container** | `brainlifemeeg/mne:1.12.1` |
| **Resources** | 8 CPUs · 20 GB memory · 8 h walltime |
| **Run it** | [doi.org/10.25663/brainlife.app.954](https://doi.org/10.25663/brainlife.app.954) |

#### Inputs

| Input | Datatype | Required | Description |
|---|---|---|---|
| `epo` | `neuro/meeg/mne/epochs` | yes | Epoched MEG/EEG data in MNE epochs .fif format. |

#### Outputs

| Output | Datatype | Description |
|---|---|---|
| `out_dir` | `neuro/meeg/mne/epochs` | Cleaned epochs (`meg-epo.fif`: bad epochs dropped; with `local`, bad channels also interpolated), tagged `autoreject`, plus `info.txt` summarizing the dropped epochs, interpolated channels and, with `global`, the thresholds. |
| `out_figs` | — | Reject log (`local`) or drop log (`global`) as `reject_log.png`, and before/after epoch images (`epochs_before.png`, `epochs_after.png`); not archived, shown in `product.json`. |
| `out_report` | `report/html` | HTML QC report (`report.html`) with the original epochs, the reject or drop log and the cleaned epochs. |

<details>
<summary><b>Parameters</b> (10)</summary>

| Parameter | Type | Default | Description |
|---|---|---|---|
| `method` | string | `local` | `local`: per-channel thresholds, interpolation and epoch dropping (`AutoReject`). `global`: one peak-to-peak threshold per channel type (`get_rejection_threshold`), epochs above it dropped, nothing interpolated. Any other value fails the App. |
| `n_interpolate` | string | `1,4,32` | Candidate values (comma-separated integers) for the number of channels to interpolate per epoch, tried during cross-validation. A value that cannot be parsed fails the App. |
| `consensus` | string | 11 values from `0` to `1` | Candidate consensus fractions (comma-separated floats). Empty = 11 evenly spaced values between 0 and 1. A value that cannot be parsed fails the App. |
| `cv` | number | `10` (`local`), `5` (`global`) | Number of cross-validation folds. |
| `picks` | string | none (all data channels) | `local`: channel type to run on (e.g. `eeg`, `meg`). `global`: comma-separated channel types to learn a threshold for, among `mag`, `grad`, `meg`, `eeg`, `eog`, `hbo`, `hbr`, `ecog`, `seeg`. Empty = every type present (`global` includes EOG). |
| `thresh_method` | string | `bayesian_optimization` | Threshold search strategy: `bayesian_optimization` or `random_search` (`local` only; `global` always uses Bayesian optimization and fails with `random_search`). |
| `random_state` | number | none (unseeded) | Random seed for reproducibility. Empty = results can vary between runs. |
| `n_jobs` | number | `1` | Parallel jobs for the cross-validated search (`local` only); should match the allocated CPUs (this App requests 8). |
| `reject_tmin` | number | epoch start | `global` only: start (s) of the window on which thresholds are learned and epochs judged. Must be empty with `local`. |
| `reject_tmax` | number | epoch end | `global` only: end (s) of that window; an artifact after it does not drop the epoch. Must be empty with `local`. |

</details>

<!-- brainlife-app:end -->

## Running the App

### On brainlife.io

Open the App at [doi.org/10.25663/brainlife.app.954](https://doi.org/10.25663/brainlife.app.954), choose your epoched MEG/EEG data (`neuro/meeg/mne/epochs`) as the `epo` input, set the parameters and press **Execute**. The cleaned epochs are saved to your project as `neuro/meeg/mne/epochs`; the QC figures (`out_figs/`), the HTML report (`out_report/report.html`) and `product.json` are produced in the task's working directory and shown on the task page.

### Locally

You need [Singularity/Apptainer](https://apptainer.org/) (the App runs in `brainlifemeeg/mne:1.12.1`).

1. Clone this repository with its submodule:

   ```bash
   git clone --recurse-submodules --branch v1.0 https://github.com/BrainlifeMEEG/autoreject.git
   cd autoreject
   ```

2. Create `config.json` with the path to your input and the parameters:

   ```json
   {
       "epo": "/path/to/sub-01_task-example_epo.fif",
       "method": "local",
       "n_interpolate": "1,4,32",
       "consensus": "",
       "cv": 10,
       "picks": "",
       "thresh_method": "bayesian_optimization",
       "random_state": 42,
       "n_jobs": 8,
       "reject_tmin": "",
       "reject_tmax": ""
   }
   ```

3. Run the App:

   ```bash
   ./main
   ```

## Configuration Parameters

| key | type | default | description |
|---|---|---|---|
| `method` | string | `"local"` | `local`: `autoreject.AutoReject` (per-channel thresholds, interpolation, epoch dropping). `global`: `autoreject.get_rejection_threshold` (one peak-to-peak threshold per channel type; epochs above it are dropped, nothing is interpolated). Any other value fails the App. |
| `n_interpolate` | string (comma-separated integers) | `"1,4,32"` | Candidate values for the number of channels to interpolate per epoch, tried during cross-validation. A value that cannot be parsed fails the App. |
| `consensus` | string (comma-separated floats) | 11 evenly spaced values from 0 to 1 | Candidate values for the fraction of channels that must agree an epoch is bad. If empty, defaults to 11 evenly spaced values between 0 and 1. A value that cannot be parsed fails the App. |
| `cv` | number | `10` (`local`), `5` (`global`) | Number of cross-validation folds. |
| `picks` | string | none (all data channels) | `local`: channel type to run on (e.g. `eeg`, `meg`); if empty, autoreject infers channels from the data. `global`: comma-separated channel types to learn a threshold for (`mag`, `grad`, `meg`, `eeg`, `eog`, `hbo`, `hbr`, `ecog`, `seeg`); if empty, every type present, EOG included. A type absent from the data fails the App. |
| `thresh_method` | string | `"bayesian_optimization"` | Threshold search strategy: `bayesian_optimization` or `random_search` (`local` only). Any other value fails the App, and so does `random_search` with `global`, which always uses Bayesian optimization. |
| `random_state` | number | none (unseeded) | Random seed for reproducibility. If empty, results will vary between runs. |
| `n_jobs` | number | `1` | Number of parallel jobs for the cross-validated search (`local` only). Should match the job's allocated CPU count (this App requests 8). |
| `reject_tmin` | number | epoch start | `global` only: start (s) of the window on which the thresholds are learned and each epoch is judged. Setting it with `local` fails the App. |
| `reject_tmax` | number | epoch end | `global` only: end (s) of that window; an artifact after it does not drop the epoch. Setting it with `local` fails the App. |

## Local Testing

```bash
# Update config.json with your epoched data path, then:
python main.py
```

## Technical Details

`autoreject` fits a cross-validated model that learns, per channel type, how many channels can be interpolated within an epoch and how many bad channels are tolerated before the epoch is dropped outright, rather than relying on a single fixed peak-to-peak amplitude threshold. This App calls the [autoreject](https://autoreject.github.io/stable/index.html) package's `autoreject.AutoReject` to fit this model on MNE-Python epoched data and transform the epochs accordingly (`method` `local`).

With `method` `global`, the App calls `autoreject.get_rejection_threshold` instead: for each channel type it learns, by cross-validated Bayesian optimization, the single peak-to-peak amplitude above which an epoch is rejected, then drops every epoch that exceeds the threshold of any channel type (`Epochs.drop_bad`). Each dropped epoch's drop log names the channels that exceeded it. When `reject_tmin`/`reject_tmax` are set, both the learning and the rejection use only that window of each epoch, so an artifact outside it (e.g. a blink after the interval of interest) keeps the epoch. Because the EOG channels get their own threshold, epochs with blinks are dropped rather than corrected. The learned thresholds are reported in `product.json` and `info.txt`.

The fit prints timestamped progress to the job log. The cleaned epochs are written to `out_dir/meg-epo.fif` and reloaded with `mne.read_epochs` before the App exits successfully.

## Citing

If you use this App, please cite it, the software it builds on and brainlife.io:

- Automated Cleaning of MEG/EEG Epochs with Autoreject. brainlife.io App. [doi:10.25663/brainlife.app.954](https://doi.org/10.25663/brainlife.app.954)
- Gramfort A, et al. MEG and EEG data analysis with MNE-Python. Front Neurosci 7(267):1-13 (2013). [doi:10.3389/fnins.2013.00267](https://doi.org/10.3389/fnins.2013.00267)
- Jas M, Engemann D, Bekhti Y, Raimondo F, Gramfort A. Autoreject: Automated artifact rejection for MEG and EEG data. *NeuroImage* 159:417-429 (2017). [doi:10.1016/j.neuroimage.2017.06.030](https://doi.org/10.1016/j.neuroimage.2017.06.030)
- Hayashi S, Caron BA, Heinsfeld AS, et al. brainlife.io: a decentralized and open-source cloud platform to support neuroscience research. *Nature Methods* 21:809–813 (2024). [doi:10.1038/s41592-024-02237-2](https://doi.org/10.1038/s41592-024-02237-2)
- Avesani P, McPherson B, Hayashi S, et al. The open diffusion data derivatives, brain data upcycling via integrated publishing of derivatives and reproducible open cloud services. *Scientific Data* 6:69 (2019). [doi:10.1038/s41597-019-0073-y](https://doi.org/10.1038/s41597-019-0073-y)

## Authors

- Maximilien Chaumon (https://github.com/dnacombo)

## Funding

[![Wellcome-226486/Z/22/Z](https://img.shields.io/badge/Wellcome-226486%2FZ%2F22%2FZ-purple.svg)](https://wellcome.org/)
[![NIH-NINDS-U24NS140384](https://img.shields.io/badge/NIH_NINDS-U24NS140384-green.svg)](https://reporter.nih.gov/project-details/11261037)
[![NIH-NINDS-UM1NS132207](https://img.shields.io/badge/NIH_NINDS-UM1NS132207-green.svg)](https://reporter.nih.gov/project-details/11411328)
[![NIH-NIBIB-R01EB029272](https://img.shields.io/badge/NIH_NIBIB-R01EB029272-green.svg)](https://reporter.nih.gov/project-details/10262925)
[![NIH-NIBIB-R01EB030896](https://img.shields.io/badge/NIH_NIBIB-R01EB030896-green.svg)](https://reporter.nih.gov/project-details/10428625)
[![NIH-NIMH-R01MH126699](https://img.shields.io/badge/NIH_NIMH-R01MH126699-green.svg)](https://reporter.nih.gov/project-details/10460628)
[![NIH-NIDCD-R01DC020088](https://img.shields.io/badge/NIH_NIDCD-R01DC020088-green.svg)](https://reporter.nih.gov/project-details/11140284)
[![NSF-BCS-1734853](https://img.shields.io/badge/NSF_BCS-1734853-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=1734853)
[![NSF-BCS-2203524](https://img.shields.io/badge/NSF_BCS-2203524-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=2203524)
[![NSF-IIS-1636893](https://img.shields.io/badge/NSF_IIS-1636893-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=1636893)
[![NSF-OAC-2148729](https://img.shields.io/badge/NSF_OAC-2148729-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=2148729)
[![NSF-IIS-1912270](https://img.shields.io/badge/NSF_IIS-1912270-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=1912270)
[![NSF-IIS-2148700](https://img.shields.io/badge/NSF_IIS-2148700-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=2148700)
[![NSF-OAC-1916518](https://img.shields.io/badge/NSF_OAC-1916518-blue.svg)](https://www.nsf.gov/awardsearch/showAward?AWD_ID=1916518)
[![ANR-20-NEUC-0004](https://img.shields.io/badge/ANR-20--NEUC--0004-orange.svg)](https://anr.fr/Project-ANR-20-NEUC-0004/)

<sub>brainlife.io, which runs this App, is publicly funded by Wellcome, the U.S. National Institutes of Health and the U.S. National Science Foundation; acknowledging that support helps keep it running. These Apps were also supported by the French Agence Nationale de la Recherche (ANR-20-NEUC-0004).</sub>

## License

Copyright (c) 2026 MEEG Brainlife team. Licensed under AGPL-3.0, see [license.txt](license.txt).
