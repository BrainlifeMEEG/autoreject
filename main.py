"""
Automatically detect and repair or drop bad epochs in MEG/EEG epoched data.

This app uses the autoreject package (Jas et al., 2017) in one of two modes:
- method='local' (default): fit a cross-validated model estimating, per
  channel type, how many channels can be interpolated per epoch and how many
  bad channels are tolerated before an epoch is dropped outright.
- method='global': learn one peak-to-peak rejection threshold per channel
  type (autoreject.get_rejection_threshold) and drop every epoch that exceeds
  it on any channel; nothing is interpolated. The thresholds can be learned
  and applied on a time window (reject_tmin/reject_tmax) instead of the
  whole epoch.

Inputs:
    - epo: Path to MNE epochs .fif file

Outputs:
    - out_dir/meg-epo.fif: Cleaned epochs (bad epochs dropped, bad channels interpolated)
    - out_dir/info.txt: Summary of dropped epochs / interpolated channels
    - out_figs/reject_log.png: Reject log (local) or drop log (global)
    - out_figs/epochs_before.png, out_figs/epochs_after.png: Before/after comparison
    - out_report/report.html: MNE Report
    - product.json: Metadata about the cleaning
"""

# Copyright (c) 2026 brainlife.io
#
# Automated artifact rejection/repair on MNE epochs using autoreject.
#
# Authors:
# - Maximilien Chaumon (https://github.com/dnacombo)

import sys
import os
import datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'brainlife_utils'))

# Standard imports
import mne
import numpy as np
import matplotlib.pyplot as plt
from autoreject import AutoReject, get_rejection_threshold

# Import shared utilities
from brainlife_utils import (
    load_config,
    setup_matplotlib_backend,
    ensure_output_dirs,
    create_product_json,
    add_info_to_product,
    add_image_to_product,
    exit_with_error,
    require_config_keys
)

mne.set_log_level('WARNING')
setup_matplotlib_backend()

# Ensure output directories exist
ensure_output_dirs('out_dir', 'out_figs', 'out_report')

# Load configuration
config = load_config()
require_config_keys(config, ['epo'])

# == LOAD DATA ==
epochs = mne.read_epochs(config['epo'], preload=True)
print(f'Loaded {len(epochs)} epochs', flush=True)

product_items = []

# == PARSE PARAMETERS ==
# An invalid parameter fails the task: falling back to a default would run a
# different cleaning than the one asked for, with nothing to show for it.
def is_blank(value):
    return value in (None, '', 'None')


def parse_list(key, cast, default):
    value = config.get(key)
    if is_blank(value):
        return default
    try:
        parsed = [cast(x.strip()) for x in str(value).split(',') if x.strip()]
    except ValueError:
        parsed = []
    if not parsed:
        exit_with_error(product_items,
                        f"'{key}' must be a comma-separated list of {cast.__name__} values, got {value!r}.")
    return parsed


def parse_int(key, default, minimum):
    value = config.get(key)
    if is_blank(value):
        return default
    try:
        number = int(str(value).strip())
    except ValueError:
        exit_with_error(product_items, f"'{key}' must be an integer, got {value!r}.")
    if minimum is not None and number < minimum:
        exit_with_error(product_items, f"'{key}' must be >= {minimum}, got {number}.")
    return number


def parse_float(key):
    value = config.get(key)
    if is_blank(value):
        return None
    try:
        return float(str(value).strip())
    except ValueError:
        exit_with_error(product_items, f"'{key}' must be a number (seconds), got {value!r}.")


method = config.get('method') or 'local'
if method not in ('local', 'global'):
    exit_with_error(product_items, f"'method' must be 'local' or 'global', got {method!r}.")

n_interpolate = parse_list('n_interpolate', int, [1, 4, 32])
if any(n < 1 for n in n_interpolate):
    exit_with_error(product_items, f"'n_interpolate' values must be >= 1, got {n_interpolate}.")
consensus = parse_list('consensus', float, list(np.linspace(0, 1.0, 11)))
if any(not 0 <= c <= 1 for c in consensus):
    exit_with_error(product_items, f"'consensus' values must be between 0 and 1, got {consensus}.")
cv = parse_int('cv', 10 if method == 'local' else 5, 2)
picks = config.get('picks') or None
thresh_method = config.get('thresh_method') or 'bayesian_optimization'
if thresh_method not in ('bayesian_optimization', 'random_search'):
    exit_with_error(product_items,
                    f"'thresh_method' must be 'bayesian_optimization' or 'random_search', got {thresh_method!r}.")
random_state = parse_int('random_state', None, None)
n_jobs = parse_int('n_jobs', 1, 1)
reject_tmin = parse_float('reject_tmin')
reject_tmax = parse_float('reject_tmax')

GLOBAL_CH_TYPES = ('mag', 'grad', 'eeg', 'eog', 'hbo', 'hbr', 'ecog', 'seeg')
if method == 'local':
    if reject_tmin is not None or reject_tmax is not None:
        exit_with_error(product_items,
                        "'reject_tmin'/'reject_tmax' only apply to method='global'; "
                        "leave them empty with method='local'.")
    add_info_to_product(
        product_items,
        f'method=local, n_interpolate={n_interpolate}, '
        f'consensus={[round(c, 2) for c in consensus]}, cv={cv}'
    )
else:
    if thresh_method != 'bayesian_optimization':
        exit_with_error(product_items,
                        "method='global' always searches thresholds by Bayesian optimization; "
                        f"set 'thresh_method' to 'bayesian_optimization' (got {thresh_method!r}).")
    ch_types = None
    if picks:
        ch_types = []
        for name in (x.strip() for x in str(picks).split(',') if x.strip()):
            ch_types += ['mag', 'grad'] if name == 'meg' else [name]
        unknown = [c for c in ch_types if c not in GLOBAL_CH_TYPES]
        if unknown:
            exit_with_error(product_items,
                            f"With method='global', 'picks' must list channel types among "
                            f"{', '.join(GLOBAL_CH_TYPES)} or 'meg'; got {unknown}.")
        missing = [c for c in ch_types if c not in epochs]
        if missing:
            exit_with_error(product_items,
                            f"'picks' asks for channel types absent from the data: {missing}.")
    crop_tmin = epochs.tmin if reject_tmin is None else reject_tmin
    crop_tmax = epochs.tmax if reject_tmax is None else reject_tmax
    if not epochs.tmin <= crop_tmin < crop_tmax <= epochs.tmax:
        exit_with_error(product_items,
                        f"The rejection window [{crop_tmin}, {crop_tmax}] s must lie within the "
                        f"epochs ([{epochs.tmin:.3f}, {epochs.tmax:.3f}] s) with reject_tmin < reject_tmax.")
    add_info_to_product(
        product_items,
        f'method=global, channel types={ch_types or "all present"}, cv={cv}, '
        f'rejection window=[{crop_tmin:.3f}, {crop_tmax:.3f}] s. '
        'n_interpolate, consensus and n_jobs are not used by this method.'
    )

# == PLOT BEFORE ==
fig = epochs.plot_image(picks='data', combine='gfp', show=False)
fig[0].savefig(os.path.join('out_figs', 'epochs_before.png'))
plt.close(fig[0])

# == FIT AUTOREJECT ==
if method == 'local':
    # n_jobs defaults to 1 (AutoReject's own default) unless the caller passes
    # a higher value matching the job's actual CPU allocation -- the CV grid
    # search over n_interpolate x consensus candidates parallelizes across
    # it, so leaving this at 1 wastes however many cores Slurm allocated.
    # verbose=True (not the previous False): AutoReject has real per-candidate
    # progress reporting by default: silencing it was making a genuinely
    # multi-hour CV search (confirmed on the ICM cluster: still running past
    # 4h with zero log output, eventually Slurm-walltime-killed) indistinguish-
    # able from a hang, the exact same ambiguity already found+fixed for
    # ICA-fit (see that app's own commit history for the pattern).
    print(f'[{datetime.datetime.now().isoformat()}] Starting AutoReject fit '
          f'(n_interpolate={n_interpolate}, consensus={len(consensus)} values, '
          f'cv={cv}, n_jobs={n_jobs}) on {len(epochs)} epochs...', flush=True)
    ar = AutoReject(
        n_interpolate=n_interpolate,
        consensus=consensus,
        cv=cv,
        picks=picks,
        thresh_method=thresh_method,
        random_state=random_state,
        n_jobs=n_jobs,
        verbose=True,
    )
    ar.fit(epochs)
    print(f'[{datetime.datetime.now().isoformat()}] AutoReject fit done, '
          f'transforming...', flush=True)
    epochs_clean, reject_log = ar.transform(epochs, return_log=True)

    # == SUMMARY STATS ==
    n_bad_epochs = int(reject_log.bad_epochs.sum())
    pct_bad_epochs = 100 * n_bad_epochs / len(epochs)
    n_interpolated = int((reject_log.labels == 2).sum())

    msg = (f'Dropped {n_bad_epochs}/{len(epochs)} epochs ({pct_bad_epochs:.1f}%); '
           f'interpolated {n_interpolated} channel-epoch instances')
    print(msg)
    add_info_to_product(product_items, msg, 'success')

    # == PLOT REJECT LOG ==
    fig_log = reject_log.plot('horizontal', show=False)
    reject_log_path = os.path.join('out_figs', 'reject_log.png')
    fig_log.savefig(reject_log_path)
    plt.close(fig_log)
else:
    # Thresholds are learned on the rejection window only, and applied on the
    # same window: an artifact outside it does not drop the epoch.
    print(f'[{datetime.datetime.now().isoformat()}] Learning global rejection thresholds '
          f'(cv={cv}) on {len(epochs)} epochs...', flush=True)
    window = epochs.copy().crop(crop_tmin, crop_tmax)
    reject = get_rejection_threshold(window, random_state=random_state,
                                     ch_types=ch_types, cv=cv, verbose=True)
    if not reject:
        exit_with_error(product_items, 'No rejection threshold could be learned: '
                        'the epochs hold none of the requested channel types.')
    units = {'mag': (1e15, 'fT'), 'grad': (1e13, 'fT/cm'), 'eeg': (1e6, 'uV'), 'eog': (1e6, 'uV')}
    thresh_txt = ', '.join(
        f'{k}={v * units[k][0]:.1f} {units[k][1]}' if k in units else f'{k}={v:.3g}'
        for k, v in reject.items())
    add_info_to_product(product_items, f'Global rejection thresholds (peak-to-peak): {thresh_txt}')
    window.drop_bad(reject=reject)
    kept = set(window.selection)
    to_drop = [i for i, sel in enumerate(epochs.selection) if sel not in kept]
    epochs_clean = epochs.copy()
    for i in sorted(to_drop, reverse=True):  # one call per epoch keeps each one's channel list
        epochs_clean.drop([i], reason=window.drop_log[epochs.selection[i]])
    n_bad_epochs = len(to_drop)
    pct_bad_epochs = 100 * n_bad_epochs / len(epochs)
    n_interpolated = 0
    msg = f'Dropped {n_bad_epochs}/{len(epochs)} epochs ({pct_bad_epochs:.1f}%)'
    print(msg)
    add_info_to_product(product_items, msg, 'success')
    if len(epochs_clean) == 0:
        exit_with_error(product_items, 'Every epoch exceeded the learned thresholds; nothing is left.')
    fig_log = epochs_clean.plot_drop_log(show=False)
    reject_log_path = os.path.join('out_figs', 'reject_log.png')
    fig_log.savefig(reject_log_path)
    plt.close(fig_log)

# == PLOT AFTER ==
fig = epochs_clean.plot_image(picks='data', combine='gfp', show=False)
fig[0].savefig(os.path.join('out_figs', 'epochs_after.png'))
plt.close(fig[0])

# == SAVE CLEANED EPOCHS ==
out_epo_path = os.path.join('out_dir', 'meg-epo.fif')
epochs_clean.save(out_epo_path, overwrite=True)

# Validate round-trip before declaring success
_ = mne.read_epochs(out_epo_path, preload=False)
print(f'Verified {out_epo_path} reloads successfully')

# == SAVE INFO TEXT ==
info_text = (
    f'Epochs before: {len(epochs)}\n'
    f'Epochs dropped: {n_bad_epochs} ({pct_bad_epochs:.1f}%)\n'
    f'Epochs remaining: {len(epochs_clean)}\n'
    f'Channel-epoch instances interpolated: {n_interpolated}\n'
    f'Method: {method}\n'
)
if method == 'global':
    info_text += f'Rejection thresholds: {thresh_txt}\nRejection window: [{crop_tmin:.3f}, {crop_tmax:.3f}] s\n'
with open(os.path.join('out_dir', 'info.txt'), 'w') as f:
    f.write(info_text)

# == CREATE REPORT ==
report = mne.Report(title='Autoreject Report')
report.add_epochs(epochs=epochs, title='Original Epochs')
report.add_image(image=reject_log_path, title='Reject Log' if method == 'local' else 'Drop Log')
report.add_epochs(epochs=epochs_clean, title='Cleaned Epochs')
report.save(os.path.join('out_report', 'report.html'), overwrite=True, verbose=False, open_browser=False)

# == CREATE PRODUCT.JSON ==
add_image_to_product(product_items, name='Reject log' if method == 'local' else 'Drop log',
                     filepath=reject_log_path)
add_image_to_product(product_items, name='Epochs before cleaning', filepath=os.path.join('out_figs', 'epochs_before.png'))
add_image_to_product(product_items, name='Epochs after cleaning', filepath=os.path.join('out_figs', 'epochs_after.png'))
create_product_json(product_items)
